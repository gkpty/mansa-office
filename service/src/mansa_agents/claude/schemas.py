"""What Claude must return when it reads a supplier order document.

Claude reads and maps; code decides. Nothing here is matched or computed by
Claude beyond copying what the file says.

One order passes through several documents, and Pablo reads all of them:

* ``container_loading`` – Gabriel's list of what goes in the container:
  supplier item codes (``N/A`` for products the supplier has not coded yet),
  quantities, product and carton sizes. No prices, no Mansa SKUs.
* ``order_sheet`` – the order in Mansa's format: SKU, name, supplier ref,
  dimensions, barcode.
* ``proforma_invoice`` – the supplier's PI confirming the order, with prices,
  extra charges and the deposit.
"""

from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

DocumentKind = Literal[
    "container_loading", "order_sheet", "proforma_invoice", "purchase_order", "other"
]


class _Strict(BaseModel):
    model_config = ConfigDict(extra="forbid")


SizeUnit = Literal["mm", "cm", "in"]


class Carton(_Strict):
    """One box size a product ships in. A multibox product has one per box."""

    box_count: int | None = Field(description="Boxes of this size on the whole line, as printed")
    size: str | None = Field(description="Box size exactly as printed, such as '628x600x827'")
    cbm: float | None = Field(description="Volume as printed for this row")
    gross_weight_kg: float | None


class OrderHeader(_Strict):
    document_kind: DocumentKind
    supplier_name: str | None = Field(description="Supplier as written in the file")
    order_reference: str | None = Field(description="PI, PO or order number as printed")
    order_date: str | None = Field(description="ISO date YYYY-MM-DD if the file states one")
    currency: str | None = Field(description="ISO 4217 code, such as USD")
    subtotal: float | None = Field(description="Sum of the product lines as printed")
    total: float | None = Field(description="Order total as printed, including charges")
    deposit_percent: float | None = Field(description="Deposit percentage in the payment terms")
    deposit_amount: float | None = Field(description="Deposit amount as printed")
    balance_amount: float | None = Field(description="Final or balance payment as printed")
    incoterm: str | None = Field(description="FOB, EXW, CIF…")
    delivery: str | None = Field(description="Delivery or shipping date as printed")


class OrderLine(_Strict):
    source_row: int | None = Field(
        description="First row number of the line in the sheet, or its line number in a PDF"
    )
    sku: str | None = Field(description="Mansa SKU, only if the file has a SKU column")
    vendor_code: str | None = Field(
        description=(
            "Supplier item code exactly as printed, including a finish suffix such as "
            "'F3'. Null when the file says N/A or leaves it blank."
        )
    )
    name: str
    description: str | None = Field(description="Materials, finish, fabric, notes as printed")
    quantity: float | None = Field(description="Pieces ordered; null on an order sheet without")
    unit_cost: float | None = Field(description="The unit price the line total is computed from")
    list_unit_cost: float | None = Field(
        description=(
            "A second, base unit price when the file shows two (such as a price before a "
            "small-quantity surcharge)"
        )
    )
    line_total: float | None
    barcode: str | None
    size: str | None = Field(description="Product size exactly as printed, such as '558x530x757'")
    size_unit: SizeUnit | None = Field(
        description="Unit of the product and carton sizes, as the file states or clearly implies"
    )
    cartons: list[Carton] = Field(
        description="One entry per box size. Several rows of carton sizes under one product "
        "are one multibox product."
    )


class Charge(_Strict):
    """A non-product amount on the order: freight, duty, storage, samples."""

    description: str
    amount: float


class PurchaseOrderExtraction(_Strict):
    # Keep this model small: structured outputs compile it to a grammar with a
    # size limit, and this schema sits close to it. Test a new field with a
    # real request before relying on it.
    header: OrderHeader
    column_mappings: list[str] = Field(
        description=(
            "One entry per column: 'header → field'. Fields: sku, vendor_code, name, "
            "description, quantity, unit_cost, list_unit_cost, line_total, barcode, size, "
            "cartons, carton_size, carton_cbm, gross_weight_kg, net_weight_kg, photo, note"
        )
    )
    lines: list[OrderLine]
    charges: list[Charge]
    notes: list[str] = Field(description="Anything ambiguous the reader should check")

    @property
    def unmapped_columns(self) -> list[str]:
        """Headers mapped to 'none'."""
        out = []
        for entry in self.column_mappings:
            source, _, target = entry.rpartition("→")
            if source and target.strip().lower() in ("none", "null", ""):
                out.append(source.strip())
        return out
