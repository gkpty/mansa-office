"""Reads a supplier's purchase order with Claude and returns it as structured data."""

from __future__ import annotations

import base64
import logging
from dataclasses import dataclass
from typing import Literal

import anthropic
from anthropic.types.beta import BetaContentBlockParam, BetaMessageParam

from ..files.images import media_type
from .schemas import PurchaseOrderExtraction

logger = logging.getLogger(__name__)

FileKind = Literal["pdf", "xlsx", "csv", "image"]

INSTRUCTIONS = """\
You are reading a document from a furniture order between Mansa Furniture and \
one of its suppliers, so its lines can be checked and loaded into Odoo. Say \
which kind it is:

- container_loading: what goes in the container. Supplier item codes (N/A for \
products not coded yet), quantities in pieces and cartons, product and carton \
sizes. Usually no prices and no Mansa SKUs.
- order_sheet: Mansa's order: SKU, name, supplier ref, dimensions, barcode.
- proforma_invoice: the supplier's PI confirming the order, with prices, extra \
charges and payment terms.
- purchase_order or other: anything else.

Copy what the file says; do not compute, round, convert or guess values. \
Leave a field null when the file does not state it. Keep SKUs, barcodes and \
supplier codes exactly as written, including finish suffixes such as "F3", \
leading zeros and dashes; a code written N/A is null.

Return one line per product. When several rows under one product give only \
carton sizes, they are extra boxes of that product: add one carton per row to \
that product's line, not new lines. Copy each \
row's carton count as printed. Copy sizes as printed and name their unit.

When a line shows two unit prices, unit_cost is the one the line total uses \
and list_unit_cost is the other. Put freight, duty, storage and similar \
amounts in charges, not lines. Skip totals and empty rows. Map every column \
header to a field or list it as unmapped. In notes, say what is \
missing, unclear or inconsistent in the file; do not explain or check its \
arithmetic, which is done separately.
"""


@dataclass(frozen=True)
class ReadResult:
    extraction: PurchaseOrderExtraction
    model: str
    input_tokens: int
    output_tokens: int


class RefusedError(Exception):
    pass


def content_blocks(
    kind: FileKind, content: bytes | str, filename: str, *, ask: str
) -> list[BetaContentBlockParam]:
    """The file as Claude reads it: a PDF, a photo, or a workbook already turned into text."""
    if kind in ("xlsx", "csv"):
        assert isinstance(content, str)
        source = "Excel" if kind == "xlsx" else "CSV"
        return [
            {
                "type": "text",
                "text": f"Document from the {source} file {filename!r}, one line per row:"
                f"\n\n{content}",
            }
        ]
    assert isinstance(content, bytes)
    data = base64.standard_b64encode(content).decode("ascii")
    if kind == "image":
        return [
            {"type": "text", "text": f"Photo {filename!r}:"},
            {
                "type": "image",
                "source": {"type": "base64", "media_type": media_type(content), "data": data},
            },
            {
                "type": "text",
                "text": f"{ask} It is a photo: read only what is legible, and say in notes what is not.",
            },
        ]
    return [
        {
            "type": "document",
            "source": {"type": "base64", "media_type": "application/pdf", "data": data},
            "title": filename,
        },
        {"type": "text", "text": ask},
    ]


async def read_purchase_order(
    client: anthropic.AsyncAnthropic,
    *,
    model: str,
    kind: FileKind,
    content: bytes | str,
    filename: str,
) -> ReadResult:
    """content is the PDF bytes, or the workbook already turned into text."""
    blocks = content_blocks(kind, content, filename, ask="Read this order document.")

    messages: list[BetaMessageParam] = [{"role": "user", "content": blocks}]
    response = await client.beta.messages.parse(
        model=model,
        max_tokens=16000,
        system=INSTRUCTIONS,
        messages=messages,
        output_config={"effort": "medium"},
        output_format=PurchaseOrderExtraction,
        betas=["server-side-fallback-2026-07-01"],
        fallbacks="default",
    )

    if response.stop_reason == "refusal":
        raise RefusedError(str(response.stop_details))
    if response.stop_reason == "max_tokens":
        raise ValueError("The order is too long to read in one pass; split the file.")
    parsed = response.parsed_output
    if parsed is None:
        raise ValueError("Claude returned no structured output.")

    usage = response.usage
    logger.info(
        "read_purchase_order model=%s in=%s out=%s lines=%s",
        response.model,
        usage.input_tokens,
        usage.output_tokens,
        len(parsed.lines),
    )
    return ReadResult(
        extraction=parsed,
        model=response.model,
        input_tokens=usage.input_tokens,
        output_tokens=usage.output_tokens,
    )
