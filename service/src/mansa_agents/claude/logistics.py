"""Shipping documents for an order: Claude reads, code decides.

One reader for everything that comes after the purchase order: the
forwarder's freight quotation, the booking confirmation, the bill of lading,
the arrival notice, the customs declaration, and the bills for freight,
duties, customs brokerage, local transport and handling.

Claude copies what the document says and names each amount's kind of cost.
Currency conversion, estimates and how costs are split over products are
worked out in code (purchasing/shipment.py), never here.
"""

from __future__ import annotations

import logging
from typing import Literal

import anthropic
from pydantic import Field

from .reader import FileKind, RefusedError, content_blocks
from .schemas import _Strict

logger = logging.getLogger(__name__)

LogisticsKind = Literal[
    "freight_quote",
    "booking",
    "bill_of_lading",
    "arrival_notice",
    "customs_declaration",
    "invoice",
    "other",
]

CostType = Literal[
    "freight",  # ocean or air freight, port charges at origin, BAF, fuel surcharges
    "insurance",
    "duty",  # import tariff (DAI)
    "import_tax",  # ITBMS / VAT on the import
    "customs",  # customs broker, declaration and system fees
    "local_transport",  # port to warehouse trucking
    "handling",  # terminal handling, unloading, storage, demurrage
    "other",
]


class CostItem(_Strict):
    description: str = Field(description="The charge exactly as printed")
    cost_type: CostType
    amount: float = Field(description="The amount as printed, in the line's currency")
    currency: str | None = Field(description="ISO 4217 code if the line has its own currency")


class LogisticsDocument(_Strict):
    kind: LogisticsKind
    issuer: str | None = Field(description="Who issued it: forwarder, carrier, broker, trucker")
    reference: str | None = Field(description="Quote, booking, B/L, invoice or declaration number")
    date: str | None = Field(description="Issue date, ISO YYYY-MM-DD")
    currency: str | None = Field(description="ISO 4217 code of the amounts")
    order_references: list[str] = Field(
        description="PI, PO or order numbers the document mentions, as printed"
    )
    containers: list[str] = Field(description="Container numbers, such as MSKU1234567")
    container_type: str | None = Field(description="Such as 40HC or 20GP")
    vessel: str | None = Field(description="Vessel and voyage as printed")
    port_of_loading: str | None
    port_of_discharge: str | None
    etd: str | None = Field(description="Estimated or actual departure, ISO YYYY-MM-DD")
    eta: str | None = Field(description="Estimated arrival at the port of discharge, ISO date")
    costs: list[CostItem] = Field(description="Every amount charged or quoted, one per line")
    total: float | None = Field(description="Document total as printed")
    notes: list[str] = Field(description="What is missing, unclear or conditional")


INSTRUCTIONS = """\
You are reading a shipping document for furniture Mansa Furniture imports into \
Panama by container: a forwarder's freight quotation, a booking confirmation, a \
bill of lading, an arrival notice, a customs declaration, or a bill for freight, \
duties, customs brokerage, local transport or handling. Say which kind it is and \
copy what it says.

Copy values as printed; do not compute, round, convert or guess. Leave a field \
null when the document does not state it. Dates as YYYY-MM-DD.

List every amount in costs, one per printed charge, and name its cost_type:
- freight: ocean or air freight, origin charges, BAF, fuel or peak surcharges
- insurance: cargo insurance
- duty: import tariff (DAI, arancel)
- import_tax: ITBMS, VAT or other tax on the import
- customs: customs broker, declaration, system or permit fees
- local_transport: trucking from the port to the warehouse
- handling: terminal handling, unloading, storage, demurrage, detention
- other: anything else
A quotation's amounts are quoted prices; copy them the same way. When a quote \
offers options (two carriers, 20' or 40'), copy the options and say so in notes.
"""


async def read_logistics_document(
    client: anthropic.AsyncAnthropic,
    *,
    model: str,
    kind: FileKind,
    content: bytes | str,
    filename: str,
) -> LogisticsDocument:
    response = await client.beta.messages.parse(
        model=model,
        max_tokens=8000,
        system=INSTRUCTIONS,
        messages=[
            {
                "role": "user",
                "content": content_blocks(kind, content, filename, ask="Read this document."),
            }
        ],
        output_config={"effort": "medium"},
        output_format=LogisticsDocument,
        betas=["server-side-fallback-2026-07-01"],
        fallbacks="default",
    )
    if response.stop_reason == "refusal":
        raise RefusedError(str(response.stop_details))
    if response.stop_reason == "max_tokens":
        raise ValueError(f"{filename} is too long to read in one pass; split the file.")
    parsed = response.parsed_output
    if parsed is None:
        raise ValueError("Claude returned no structured output.")
    logger.info(
        "read_logistics_document %s kind=%s in=%s out=%s",
        filename,
        parsed.kind,
        response.usage.input_tokens,
        response.usage.output_tokens,
    )
    return parsed
