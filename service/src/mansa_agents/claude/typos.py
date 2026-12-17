"""Asks Claude for spelling and wording mistakes in purchasing-sheet rows.

Plain rules (``purchasing/sheet_check.py``) catch structural errors. Claude
reads the text cells for what rules cannot: misspelled materials, a name that
contradicts its own row, inconsistent spellings of one fabric across rows.
Claude proposes; Gabriel accepts or rejects each fix; code writes it.
"""

from __future__ import annotations

import json
import logging
from collections.abc import Sequence

import anthropic
from pydantic import BaseModel, ConfigDict

from ..purchasing.sheet_check import Fix, SheetRow
from .reader import RefusedError

logger = logging.getLogger(__name__)

TEXT_COLUMNS = ("parent name", "name", "fabric name")
CONTEXT_COLUMNS = ("sku", "Subcategory", "material", "color", "upholstery")

INSTRUCTIONS = """\
You check rows of Mansa Furniture's purchasing sheet for spelling and wording \
mistakes. Each row is one product; its SKU is built from abbreviations of the \
product type, collection, materials and finish (for example \
lchr-cabo-walnut-tccia-wh-brwn is a Cabo lounge chair in walnut with Treccia \
white and brown fabric).

Report only real mistakes in the text columns (parent name, name, fabric name):
- misspelled words, including material and fabric names ("whit" for "white");
- one fabric or material spelled differently across rows, where the SKU \
abbreviation or the other rows show the right spelling;
- a name that contradicts its own SKU (wrong product type, colour or material).

Do not report style preferences, capitalisation alone, or abbreviations that \
are the sheet's normal SKU codes. Supplier and collection names are proper \
nouns: report them only when the rows themselves disagree. Give the whole \
corrected cell text as the fix, changing nothing else in it. When you are not \
sure of the right spelling, say so in the reason and still give your best fix."""


class TypoFix(BaseModel):
    model_config = ConfigDict(extra="forbid")

    sku: str
    column: str
    current: str
    proposed: str
    reason: str


class TypoReport(BaseModel):
    model_config = ConfigDict(extra="forbid")

    fixes: list[TypoFix]


async def find_typos(
    client: anthropic.AsyncAnthropic, *, model: str, rows: Sequence[SheetRow]
) -> list[Fix]:
    """Spelling and wording fixes for the text cells of ``rows``, as sheet fixes."""
    table = [
        {c: row.get(c) for c in (*CONTEXT_COLUMNS, *TEXT_COLUMNS) if row.get(c)} for row in rows
    ]
    response = await client.beta.messages.parse(
        model=model,
        max_tokens=8000,
        system=INSTRUCTIONS,
        messages=[
            {
                "role": "user",
                "content": "Check these rows:\n\n"
                + json.dumps(table, ensure_ascii=False, indent=1),
            }
        ],
        output_config={"effort": "medium"},
        output_format=TypoReport,
        betas=["server-side-fallback-2026-07-01"],
        fallbacks="default",
    )
    if response.stop_reason == "refusal":
        raise RefusedError(str(response.stop_details))
    report = response.parsed_output
    if report is None:
        raise ValueError("Claude returned no structured output.")
    logger.info(
        "find_typos in=%s out=%s fixes=%s",
        response.usage.input_tokens,
        response.usage.output_tokens,
        len(report.fixes),
    )
    return typo_fixes(report, rows)


def typo_fixes(report: TypoReport, rows: Sequence[SheetRow]) -> list[Fix]:
    """Keep only fixes that name a real row and text column and quote its current value."""
    by_sku = {row.sku: row for row in rows}
    out: list[Fix] = []
    for item in report.fixes:
        row = by_sku.get(item.sku)
        if row is None or item.column not in TEXT_COLUMNS:
            continue
        current = row.get(item.column)
        if current != item.current.strip() or item.proposed.strip() == current:
            continue
        out.append(
            Fix(
                "typo",
                row.sku,
                row.number,
                item.column,
                current,
                item.proposed.strip(),
                item.reason,
            )
        )
    return out
