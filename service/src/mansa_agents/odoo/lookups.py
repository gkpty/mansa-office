"""Read-only lookups the purchasing agent needs (ROADMAP: Odoo layer, Sprint 1)."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any

from .client import OdooClient

PRODUCT_FIELDS = ["id", "display_name", "default_code", "barcode", "categ_id", "standard_price"]


@dataclass(frozen=True)
class OdooProduct:
    id: int
    name: str
    internal_reference: str | None
    barcode: str | None
    category: str | None

    @classmethod
    def from_record(cls, record: dict[str, Any]) -> OdooProduct:
        categ = record.get("categ_id")
        return cls(
            id=record["id"],
            name=record.get("display_name") or "",
            internal_reference=record.get("default_code") or None,
            barcode=record.get("barcode") or None,
            category=categ[1] if isinstance(categ, list) and len(categ) > 1 else None,
        )


class OdooLookups:
    def __init__(self, client: OdooClient) -> None:
        self.odoo = client

    async def products_by_reference(self, references: list[str]) -> dict[str, OdooProduct]:
        """Products whose internal reference matches one of the SKUs, keyed by that SKU."""
        if not references:
            return {}
        records = await self.odoo.search_read(
            "product.product",
            [["default_code", "in", references]],
            PRODUCT_FIELDS,
        )
        return {
            r["default_code"]: OdooProduct.from_record(r) for r in records if r.get("default_code")
        }

    async def products_by_barcode(self, barcodes: list[str]) -> dict[str, OdooProduct]:
        if not barcodes:
            return {}
        records = await self.odoo.search_read(
            "product.product", [["barcode", "in", barcodes]], PRODUCT_FIELDS
        )
        return {r["barcode"]: OdooProduct.from_record(r) for r in records if r.get("barcode")}

    async def products_by_vendor_code(
        self, vendor_id: int, codes: list[str]
    ) -> dict[str, OdooProduct]:
        """Products whose vendor price line for this supplier carries one of the codes."""
        if not codes:
            return {}
        lines = await self.odoo.search_read(
            "product.supplierinfo",
            [["partner_id", "=", vendor_id], ["product_code", "in", codes]],
            ["product_code", "product_id", "product_tmpl_id"],
        )
        found: dict[str, OdooProduct] = {}
        variant_ids = [line["product_id"][0] for line in lines if line.get("product_id")]
        variants = (
            {
                r["id"]: OdooProduct.from_record(r)
                for r in await self.odoo.search_read(
                    "product.product", [["id", "in", variant_ids]], PRODUCT_FIELDS
                )
            }
            if variant_ids
            else {}
        )
        for line in lines:
            product = line.get("product_id")
            if product and product[0] in variants:
                found[line["product_code"]] = variants[product[0]]
        return found

    async def products_by_name(self, name: str, limit: int = 5) -> list[OdooProduct]:
        """Candidates by name. Never used as a match on its own: only offered as a question."""
        records = await self.odoo.search_read(
            "product.product", [["name", "ilike", name]], PRODUCT_FIELDS, limit=limit
        )
        return [OdooProduct.from_record(r) for r in records]

    async def vendors_by_name(self, name: str, limit: int = 5) -> list[dict[str, Any]]:
        return await self.odoo.search_read(
            "res.partner",
            [["name", "ilike", name], ["supplier_rank", ">", 0]],
            ["id", "name", "ref", "property_purchase_currency_id"],
            limit=limit,
        )

    async def categories(self) -> list[dict[str, Any]]:
        return await self.odoo.search_read(
            "product.category", [], ["id", "complete_name", "parent_id"]
        )

    async def kit_boms(self, template_ids: list[int]) -> list[dict[str, Any]]:
        if not template_ids:
            return []
        return await self.odoo.search_read(
            "mrp.bom",
            [["product_tmpl_id", "in", template_ids], ["type", "=", "phantom"]],
            ["id", "product_tmpl_id", "bom_line_ids", "code"],
        )

    async def packaging_model(self) -> str | None:
        """The model that holds "Box of N" packagings on this database, if any.

        Older versions use product.packaging; newer ones fold packagings into
        units of measure. Checked on the database rather than assumed.
        """
        for model in ("product.packaging", "uom.uom"):
            if await self.odoo.model_exists(model):
                return model
        return None
