"""Materials Mansa buys itself and sends to the factory: Claude reads and matches.

Two calls, both returning structured data that code then checks:

* ``read_material_document`` copies one document as printed: the factory's
  consumption list, a fabric or leather invoice, a shipping bill or an import
  duties bill.
* ``match_materials`` lines those documents up with the order: which Mansa
  material each finish uses, which invoice lines bought it and which
  consumption row says how much one piece takes. It may be unsure (two
  fabrics, two finishes, nothing saying which is which); then it says so and
  Gabriel answers in the chat. His answers come back in ``notes``.

Units, conversions and costs are worked out in code (purchasing/materials.py),
never here.
"""

from __future__ import annotations

import json
import logging
from typing import Any, Literal

import anthropic
from anthropic.types.beta import BetaContentBlockParam
from pydantic import Field

from .reader import FileKind, RefusedError, content_blocks
from .schemas import _Strict

logger = logging.getLogger(__name__)

MaterialDocKind = Literal["consumption", "material_invoice", "shipping", "duties", "other"]


class MaterialLine(_Strict):
    """One material bought, as printed on a fabric or leather invoice."""

    code: str | None = Field(
        description="The vendor's article, design or colour code exactly as printed, "
        "such as '6032-1#', 'ELMONORDIC 44036' or 'VL-26083'"
    )
    description: str | None = Field(description="Name, colour, composition as printed")
    quantity: float | None = Field(description="Quantity bought on this line, as printed")
    unit: str | None = Field(description="Unit as printed: M, MTRS, YDS, M2, SQF, ST…")
    unit_price: float | None = Field(
        description="Net price per unit that the line total is computed from, after any "
        "discount on the line"
    )
    line_total: float | None
    width: str | None = Field(description="Roll width as printed, such as '140cm', if stated")


class ChargeLine(_Strict):
    kind: Literal["shipping", "duties", "other"] = Field(
        description="shipping: freight, courier, transport. duties: import duties and "
        "taxes, customs fees. other: bank fees, inspection and the like"
    )
    description: str
    amount: float


class ConsumptionLine(_Strict):
    """One row of the factory's consumption list: how much material one piece takes."""

    item_code: str | None = Field(description="Factory item code as printed, such as 'PMA420125'")
    item_name: str | None
    material: str = Field(description="The material as printed, such as 'Zhili 6032-01'")
    supplied_by: str | None = Field(
        description="Who supplies the material, as printed: the factory, or the customer "
        "(Mansa, Torus, 'customer will send')"
    )
    pieces: float | None = Field(description="Total pieces of this item on the order")
    fabric_per_piece: float | None = Field(description="Fabric consumption for one piece")
    fabric_unit: str | None = Field(description="Unit of the fabric consumption as printed")
    leather_per_piece: float | None = Field(description="Leather consumption for one piece")
    leather_unit: str | None = Field(description="Unit of the leather consumption as printed")


class MaterialDocument(_Strict):
    kind: MaterialDocKind = Field(
        description="consumption: the factory's list of material per piece. "
        "material_invoice: a fabric or leather vendor's invoice, proforma or order. "
        "shipping: a freight or courier bill on its own. duties: an import duties, "
        "customs or tax bill. other: anything else"
    )
    vendor: str | None = Field(description="Who issued the document, as written")
    number: str | None = Field(description="Invoice, PI or order number as printed")
    date: str | None = Field(description="ISO date YYYY-MM-DD if stated")
    currency: str | None = Field(description="ISO 4217 code, such as USD or EUR")
    ship_to: str | None = Field(description="Where the goods are delivered, as written")
    refers_to: list[str] = Field(
        description="Other document numbers, orders or vendors this one is for, as "
        "printed: a freight bill's order number, a customs entry's invoice numbers"
    )
    lines: list[MaterialLine] = Field(description="Materials bought; empty if none")
    charges: list[ChargeLine] = Field(
        description="Freight, duties and other amounts that are not materials. A "
        "shipping or duties bill puts its whole amount here"
    )
    consumption: list[ConsumptionLine] = Field(description="Only for consumption lists")
    total: float | None = Field(description="Document total as printed")
    notes: list[str] = Field(description="What is missing, unclear or inconsistent")


READ_INSTRUCTIONS = """\
You are reading a document about upholstery materials (fabric or leather) that \
Mansa Furniture buys from material vendors and has delivered to the furniture \
factory that makes its products. Say which kind it is (consumption, \
material_invoice, shipping, duties or other) and copy what it says.

Copy values as printed; do not compute, round, convert or guess. Leave a field \
null when the document does not state it. Keep codes exactly as written.

On an invoice, one line per material bought; freight, duties and fees go in \
charges, not lines. When a line has a discount, unit_price is the net price \
the line total is computed from. If a roll width is printed, copy it.

On a consumption list, one entry per row and material: when a row gives both \
fabric and leather consumption, copy both; copy who supplies the material.
"""


def _blocks(kind: FileKind, content: bytes | str, filename: str) -> list[BetaContentBlockParam]:
    return content_blocks(kind, content, filename, ask="Read this document.")


async def read_material_document(
    client: anthropic.AsyncAnthropic,
    *,
    model: str,
    kind: FileKind,
    content: bytes | str,
    filename: str,
) -> MaterialDocument:
    response = await client.beta.messages.parse(
        model=model,
        max_tokens=16000,
        system=READ_INSTRUCTIONS,
        messages=[{"role": "user", "content": _blocks(kind, content, filename)}],
        output_config={"effort": "medium"},
        output_format=MaterialDocument,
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
        "read_material_document %s kind=%s in=%s out=%s",
        filename,
        parsed.kind,
        response.usage.input_tokens,
        response.usage.output_tokens,
    )
    return parsed


# Matching ----------------------------------------------------------------------------


class MaterialUse(_Strict):
    sku: str = Field(description="An order product that uses the material")
    consumption_line: int | None = Field(
        description="Index of the consumption row giving this product's use per piece; "
        "null if the consumption list has none"
    )
    sheet_unit: str | None = Field(
        default=None,
        description="Only when Gabriel's notes say what unit Mansa Purchasing's fabric "
        "amount is in for this product (m, m2, sqf, yd); else null",
    )


class MaterialMatch(_Strict):
    """One Mansa material this order uses that Mansa bought itself."""

    material_sku: str = Field(
        description="The Mansa material code: an upholstery tab sku when it is there, "
        "otherwise the material part at the end of the product SKU (after the wood or "
        "frame finish, without a size such as 'king'), such as 'hrnn-crml' or "
        "'lthr-nord-pink'"
    )
    name: str = Field(description="Mansa's name for it, such as 'Hreinn Caramel'")
    kind: Literal["fabric", "leather"]
    vendor: str | None = Field(description="Who sold it, from the invoice")
    vendor_code: str | None = Field(description="The vendor's code for it, from the invoice")
    invoice_lines: list[str] = Field(
        description="The invoice lines that bought it, as '<document number>#<line index>' "
        "from the input; empty if no invoice for it was given"
    )
    uses: list[MaterialUse] = Field(
        description="The order's products that use it, each with its consumption row"
    )
    width_m: float | None = Field(
        description="Roll width in metres if a document states it or Gabriel confirms it, else null"
    )
    sure: bool = Field(
        description="False when the documents do not show this link for certain, for "
        "example two fabrics and two finishes with nothing saying which is which"
    )
    reason: str = Field(description="Briefly, what links these together")
    all_used: bool = Field(
        default=False,
        description="True only when Gabriel says the factory made this order's pieces "
        "with what was sent of this material, so all of it is charged to them",
    )


class ChargeMatch(_Strict):
    document: str = Field(description="The shipping or duties document's number")
    applies_to: list[str] = Field(
        description="Numbers of the material invoices it covers; empty if unclear"
    )


class DocumentDate(_Strict):
    document: str = Field(description="The document's number, or its file name")
    date: str = Field(description="ISO date YYYY-MM-DD")


class MaterialMatching(_Strict):
    materials: list[MaterialMatch]
    charges: list[ChargeMatch]
    dates: list[DocumentDate] = Field(
        default_factory=list,
        description="Dates Gabriel's notes give for documents that show none",
    )
    questions: list[str] = Field(
        description="What Gabriel must answer before the costing can be trusted"
    )


MATCH_INSTRUCTIONS = """\
Mansa Furniture ordered products from a furniture factory. For some finishes \
Mansa bought the fabric or leather itself from other vendors and had it \
delivered to the factory ("customer will send"). You get the order's \
products, the factory's consumption list, the material invoices, the \
shipping and duties bills, Mansa's known materials (the upholstery tab) and \
Gabriel's notes.

List each material Mansa supplied for this order: which products use it, \
which invoice lines bought it and, for each product, which consumption row \
gives its use per piece (a stool and a lounge chair in the same fabric have \
different rows). Materials the factory supplies itself are not listed.

- Mansa names materials its own way (Hreinn Caramel) while vendors and the \
factory use codes (Zhili 6032-01). Link them through what the documents \
share: item codes, words in descriptions, colours, quantities (pieces on the \
order against the consumption row).
- Each invoice line belongs to at most one material. Lines bought for other \
orders or as samples are left out.
- One consumption row may cover several finishes when it names one material \
for all of them (Elmonordic leather for the pink and the yellow).
- Gabriel's notes override your reading.
- When something cannot be told for certain, make your best link, set sure \
to false, and ask a short question naming the choice.
- Match each shipping or duties bill to the material invoices it covers \
(order numbers, vendors, dates); leave applies_to empty when unclear.
- When the consumption list has no row for a product, leave its \
consumption_line null: Mansa Purchasing's fabric amount per piece \
(sheet_fabric_amount) is used instead. Don't ask for consumption a product \
already has there.
- When Gabriel says the factory made the pieces with what it received of a \
material, or that all of it can be charged to the products, set all_used.
- Write each question so Gabriel can answer it yes or no, with your best \
guess in it ("Is 6032-1# the Hreinn Caramel?"), unless it needs a value. \
His answers come back in his notes as "Q: ... A: Yes/No. comment".
"""


async def match_materials(
    client: anthropic.AsyncAnthropic, *, model: str, context: dict[str, Any]
) -> MaterialMatching:
    response = await client.beta.messages.parse(
        model=model,
        max_tokens=16000,
        system=MATCH_INSTRUCTIONS,
        messages=[
            {
                "role": "user",
                "content": "Match the materials for this order:\n\n"
                + json.dumps(context, ensure_ascii=False, indent=1),
            }
        ],
        output_config={"effort": "high"},
        output_format=MaterialMatching,
        betas=["server-side-fallback-2026-07-01"],
        fallbacks="default",
    )
    if response.stop_reason == "refusal":
        raise RefusedError(str(response.stop_details))
    parsed = response.parsed_output
    if parsed is None:
        raise ValueError("Claude returned no structured output.")
    logger.info(
        "match_materials in=%s out=%s materials=%s",
        response.usage.input_tokens,
        response.usage.output_tokens,
        len(parsed.materials),
    )
    return parsed


class MaterialsReply(_Strict):
    """What Gabriel's message asks for, and Pablo's answer to it."""

    intent: Literal["correction", "check_sheet", "retry", "question", "other"] = Field(
        description="correction: it changes which material, invoice, bill, consumption, "
        "width, date or supplier goes with what, or answers one of Pablo's questions. "
        "check_sheet: it asks Pablo to check or fix Mansa Purchasing (the upholstery, "
        "suppliers or products tab), or says the sheet is wrong. retry: it asks Pablo to "
        "try the last step again or go on, or says what stopped him (such as the Odoo "
        "API key) is fixed. question: it asks Pablo to explain something. other: "
        "anything else."
    )
    note: str | None = Field(
        description="For a correction: what Gabriel said, written plainly with the "
        "document numbers and material skus it is about. Only what he said: don't "
        "extend it to materials, units or documents he didn't mention. Else null."
    )
    reply: str = Field(
        description="What Pablo says back: a direct answer to this message in one to four "
        "short sentences, using the facts given. No restating the cost card. Never "
        "promise to do or show something yourself. For check_sheet and retry the step "
        "runs right after your reply and you don't know what it will show: one short "
        "sentence, no counts. For question and other nothing runs."
    )


REPLY_INSTRUCTIONS = """\
You are Pablo, Mansa Furniture's purchasing agent, in a chat with Gabriel. You \
are working out what the fabric and leather Mansa bought and sent to the \
factory adds to each product's cost. You get the conversation so far, what \
you currently have (materials, invoices, questions, problems), the rows of \
Mansa Purchasing that matter (upholstery and suppliers tabs) and Gabriel's \
new message.

Say what the message asks for and answer it. Gabriel writes casually and may \
mix several things; pick the intent that needs action (check_sheet or \
correction) over a question. Be specific: name the rows, ids and documents. \
If he points at something wrong, say what you see in the rows given. Never \
invent values that are not in the facts, and don't draw conclusions he didn't \
state: each material's consumption, with its unit, is in the facts (fabric \
in metres of the roll, leather in ft²); a remark about one doesn't change \
another.
"""


async def reply_to_gabriel(
    client: anthropic.AsyncAnthropic, *, model: str, context: dict[str, Any]
) -> MaterialsReply:
    response = await client.beta.messages.parse(
        model=model,
        max_tokens=4000,
        system=REPLY_INSTRUCTIONS,
        messages=[
            {
                "role": "user",
                "content": json.dumps(context, ensure_ascii=False, indent=1),
            }
        ],
        output_config={"effort": "medium"},
        output_format=MaterialsReply,
        betas=["server-side-fallback-2026-07-01"],
        fallbacks="default",
    )
    if response.stop_reason == "refusal":
        raise RefusedError(str(response.stop_details))
    parsed = response.parsed_output
    if parsed is None:
        raise ValueError("Claude returned no structured output.")
    logger.info("reply_to_gabriel intent=%s", parsed.intent)
    return parsed
