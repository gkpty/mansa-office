"""Pablo's purchase order intake, Sprint 1: read the file and propose the plan.

Read-only: it reads the file, Odoo and the purchasing sheet, and returns a plan.
Creating anything is Sprint 2 and happens only after Gabriel approves.
"""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import PurePath
from typing import Protocol

import anthropic

from ..claude.reader import FileKind, ReadResult, read_purchase_order
from ..claude.schemas import PurchaseOrderExtraction
from ..files.excel import csv_to_text, workbook_to_text
from ..files.images import image_for_claude
from ..odoo.lookups import OdooLookups
from .plan import Matches, Plan, Question, SheetProduct, build_plan


class PurchasingSheet(Protocol):
    """The Mansa purchasing sheet. The Google implementation comes from asset_pipeline."""

    async def products(self, skus: list[str]) -> dict[str, SheetProduct]: ...


class EmptySheet:
    """Stand-in until the Google layer is wired: every SKU is "not in the sheet"."""

    async def products(self, skus: list[str]) -> dict[str, SheetProduct]:
        return {}


@dataclass
class IntakeResult:
    read: ReadResult
    vendor_id: int | None
    plan: Plan


def file_kind(filename: str) -> FileKind:
    suffix = PurePath(filename).suffix.lower()
    if suffix == ".pdf":
        return "pdf"
    if suffix in (".xlsx", ".xlsm"):
        return "xlsx"
    if suffix == ".csv":
        return "csv"
    if suffix in (".jpg", ".jpeg", ".png"):
        return "image"
    raise ValueError(
        f"Pablo reads PDF, Excel (.xlsx), CSV, JPEG and PNG files, not {suffix or 'this file'}."
    )


def file_content(kind: FileKind, data: bytes) -> bytes | str:
    """What the reader gets: PDF bytes, a photo fit for Claude, or the workbook as text."""
    if kind == "xlsx":
        return workbook_to_text(data)
    if kind == "csv":
        return csv_to_text(data)
    if kind == "image":
        return image_for_claude(data)
    return data


async def gather_matches(
    lookups: OdooLookups, extraction: PurchaseOrderExtraction, vendor_id: int | None
) -> Matches:
    skus = sorted({line.sku.strip() for line in extraction.lines if line.sku and line.sku.strip()})
    barcodes = sorted(
        {line.barcode.strip() for line in extraction.lines if line.barcode and line.barcode.strip()}
    )
    codes = sorted(
        {
            line.vendor_code.strip()
            for line in extraction.lines
            if line.vendor_code and line.vendor_code.strip()
        }
    )

    matches = Matches(
        by_reference=await lookups.products_by_reference(skus),
        by_barcode=await lookups.products_by_barcode(barcodes),
        by_vendor_code=await lookups.products_by_vendor_code(vendor_id, codes) if vendor_id else {},
    )
    for index, line in enumerate(extraction.lines):
        sku = (line.sku or "").strip()
        found = (
            sku in matches.by_reference
            or (line.barcode or "").strip() in matches.by_barcode
            or (line.vendor_code or "").strip() in matches.by_vendor_code
        )
        if not found and line.name:
            candidates = await lookups.products_by_name(line.name)
            if candidates:
                matches.name_candidates[index] = candidates
    return matches


async def propose_plan(
    *,
    claude: anthropic.AsyncAnthropic,
    model: str,
    lookups: OdooLookups,
    sheet: PurchasingSheet,
    filename: str,
    data: bytes,
) -> IntakeResult:
    kind = file_kind(filename)
    content = file_content(kind, data)
    read = await read_purchase_order(
        claude, model=model, kind=kind, content=content, filename=filename
    )
    extraction = read.extraction

    vendor_id: int | None = None
    vendor_question: Question | None = None
    supplier = (extraction.header.supplier_name or "").strip()
    if supplier:
        vendors = await lookups.vendors_by_name(supplier)
        if len(vendors) == 1:
            vendor_id = vendors[0]["id"]
        else:
            vendor_question = Question(
                None,
                f"Which Odoo vendor is “{supplier}”?",
                [v["name"] for v in vendors] or ["Create a new vendor"],
            )
    else:
        vendor_question = Question(None, "The file does not name the supplier. Which vendor is it?")

    matches = await gather_matches(lookups, extraction, vendor_id)
    skus = [line.sku.strip() for line in extraction.lines if line.sku and line.sku.strip()]
    plan = build_plan(extraction, matches, await sheet.products(skus))
    if vendor_question:
        plan.questions.insert(0, vendor_question)
    return IntakeResult(read=read, vendor_id=vendor_id, plan=plan)
