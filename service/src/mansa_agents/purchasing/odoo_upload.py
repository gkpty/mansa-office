"""Put products from the purchasing sheet into Odoo: products, vendor prices, kits, packagings.

Two stages, as in ROADMAP.md ("Writing safely"):

1. ``plan_upload`` only reads Odoo. Every step says ``create``, ``exists`` or
   ``question`` (held back, with the reason). Nothing is written.
2. ``apply_plan`` writes the ``create`` steps, in order. Before each create it
   looks the record up again, so running the same plan twice creates nothing
   twice. Each new record gets a note naming the run that made it.

Odoo runs every JSON-2 call in its own transaction, so a run stopped halfway
leaves what it made; running it again finishes the rest.
"""

from __future__ import annotations

from collections import Counter, defaultdict
from collections.abc import Iterable
from dataclasses import dataclass, field
from enum import StrEnum
from typing import Any, Protocol

from .catalog import CatalogProduct, KitPart


class Odoo(Protocol):
    async def call(
        self,
        model: str,
        method: str,
        *,
        ids: list[int] | None = None,
        context: dict[str, Any] | None = None,
        **params: Any,
    ) -> Any: ...

    async def search_read(
        self,
        model: str,
        domain: list[Any],
        fields: list[str],
        *,
        limit: int | None = None,
        order: str | None = None,
    ) -> list[dict[str, Any]]: ...

    async def model_exists(self, model: str) -> bool: ...


class StepKind(StrEnum):
    PRODUCT = "product"
    PART = "part"
    VENDOR_PRICE = "vendor_price"
    KIT_BOM = "kit_bom"
    PACKAGING = "packaging"


class Status(StrEnum):
    CREATE = "create"
    EXISTS = "exists"
    QUESTION = "question"


ORDER = list(StepKind)


@dataclass
class Step:
    kind: StepKind
    sku: str
    status: Status
    summary: str
    values: dict[str, Any] = field(default_factory=dict)
    note: str = ""
    odoo_id: int | None = None
    # For kit BoMs: (part SKU, quantity) pairs. Resolved to ids when applied.
    components: list[tuple[str, int]] = field(default_factory=list)

    def line(self) -> str:
        tail = f": {self.note}" if self.note else ""
        ref = f" (id {self.odoo_id})" if self.odoo_id else ""
        return f"[{self.status}] {self.kind} {self.sku}: {self.summary}{ref}{tail}"


@dataclass
class UploadPlan:
    vendor_id: int | None
    currency_id: int | None
    steps: list[Step]
    questions: list[str] = field(default_factory=list)

    def by_status(self, status: Status) -> list[Step]:
        return [s for s in self.steps if s.status == status]

    def report(self) -> str:
        lines = [s.line() for s in sorted(self.steps, key=lambda s: ORDER.index(s.kind))]
        counts = {st: len(self.by_status(st)) for st in Status}
        head = ", ".join(f"{n} {st}" for st, n in counts.items())
        return "\n".join([head, *lines, *(f"? {q}" for q in self.questions)])


def m2o_id(value: Any) -> int | None:
    """Odoo returns many2one fields as [id, name], or false when empty."""
    if isinstance(value, list | tuple) and value:
        return int(value[0])
    if isinstance(value, int) and not isinstance(value, bool):
        return value
    return None


def _category_key(name: str) -> str:
    return name.strip().lower().replace("-", " ").replace("_", " ")


def _category_ids(records: Iterable[dict[str, Any]]) -> dict[str, list[int]]:
    """Odoo categories by their own name and by full path, both normalised."""
    found: dict[str, list[int]] = defaultdict(list)
    for r in records:
        full = r.get("complete_name") or r.get("name") or ""
        for key in {_category_key(full), _category_key(full.split("/")[-1])}:
            found[key].append(r["id"])
    return found


PART_CATEGORY = "Product Components"
CATEGORY_DOMINANCE = 0.6


def _category_group(sku: str) -> str:
    """Products are filed by type: the SKU prefix, with arm chairs apart from chairs."""
    tokens = sku.split("-")
    return tokens[0] + ("/arm" if "arm" in tokens[1:] else "")


async def _learned_categories(odoo: Odoo) -> tuple[dict[str, int], int | None, list[str]]:
    """Where Odoo already files each kind of product, learned from the products it has.

    Returns the category per SKU group (see ``_category_group``), the kit parts'
    category, and notes on groups with no clear answer.
    """
    parts = await odoo.search_read("product.category", [["name", "=", PART_CATEGORY]], ["id"])
    part_id = parts[0]["id"] if len(parts) == 1 else None
    records = await odoo.search_read(
        "product.template", [["default_code", "!=", False]], ["default_code", "categ_id"]
    )
    counts: dict[str, Counter[int]] = defaultdict(Counter)
    for r in records:
        categ = m2o_id(r.get("categ_id"))
        if categ and categ != part_id:
            counts[_category_group(r["default_code"])][categ] += 1
    learned: dict[str, int] = {}
    unclear: list[str] = []
    for group, counter in counts.items():
        categ, n = counter.most_common(1)[0]
        if n / sum(counter.values()) >= CATEGORY_DOMINANCE:
            learned[group] = categ
        else:
            unclear.append(group)
    return learned, part_id, unclear


async def _templates_by_code(odoo: Odoo, codes: list[str]) -> dict[str, dict[str, Any]]:
    if not codes:
        return {}
    records = await odoo.search_read(
        "product.template",
        [["default_code", "in", codes]],
        ["id", "default_code", "barcode", "name"],
    )
    return {r["default_code"]: r for r in records if r.get("default_code")}


async def _variant_ids(odoo: Odoo, codes: list[str]) -> dict[str, int]:
    if not codes:
        return {}
    records = await odoo.search_read(
        "product.product", [["default_code", "in", codes]], ["id", "default_code"]
    )
    return {r["default_code"]: r["id"] for r in records if r.get("default_code")}


async def plan_upload(
    odoo: Odoo,
    products: list[CatalogProduct],
    parts: list[KitPart],
    *,
    vendor_name: str,
    currency: str = "USD",
    hold: dict[str, str] | None = None,
) -> UploadPlan:
    """What uploading these sheet rows would do, read from Odoo and written nowhere.

    ``hold`` holds steps back with a reason: the key is a SKU (every step for
    it) or ``"<sku>:<kind>"`` for one step, such as ``"lchr-cabo-...:vendor_price"``.
    """
    hold = hold or {}
    questions: list[str] = []
    steps: list[Step] = []

    vendors = await odoo.search_read(
        "res.partner",
        [["name", "ilike", vendor_name], ["supplier_rank", ">", 0]],
        ["id", "name"],
    )
    vendor_id = vendors[0]["id"] if len(vendors) == 1 else None
    if vendor_id is None:
        questions.append(
            f"Vendor {vendor_name!r}: {len(vendors)} matches in Odoo, expected exactly one."
        )
    currencies = await odoo.search_read("res.currency", [["name", "=", currency]], ["id"])
    currency_id = currencies[0]["id"] if currencies else None
    if currency_id is None:
        questions.append(f"Currency {currency} is not active in Odoo.")

    categories = _category_ids(
        await odoo.search_read("product.category", [], ["id", "name", "complete_name"])
    )
    learned, part_category, _ = await _learned_categories(odoo)
    has_mrp = await odoo.model_exists("mrp.bom")
    units = await odoo.search_read("uom.uom", [["name", "=", "Units"]], ["id"])
    units_id = units[0]["id"] if len(units) == 1 else None

    parts_of: dict[str, list[KitPart]] = defaultdict(list)
    for part in parts:
        parts_of[part.kit_sku].append(part)

    skus = [p.sku for p in products]
    part_skus = [part.part_sku for p in products for part in parts_of.get(p.sku, [])]
    existing = await _templates_by_code(odoo, skus + part_skus)
    barcodes = [b for b in [p.barcode for p in products] + [x.barcode for x in parts] if b]
    barcode_owner = {
        r["barcode"]: r.get("default_code") or f"id {r['id']}"
        for r in (
            await odoo.search_read(
                "product.product", [["barcode", "in", barcodes]], ["id", "barcode", "default_code"]
            )
            if barcodes
            else []
        )
    }

    seen_barcodes: dict[str, str] = {}

    def held(sku: str, kind: StepKind) -> str | None:
        return hold.get(f"{sku}:{kind}") or hold.get(sku)

    def barcode_problem(sku: str, barcode: str | None) -> str | None:
        if not barcode:
            return None
        if barcode in seen_barcodes and seen_barcodes[barcode] != sku:
            return f"barcode {barcode} is also on {seen_barcodes[barcode]} in the sheet"
        seen_barcodes[barcode] = sku
        owner = barcode_owner.get(barcode)
        if owner and owner != sku:
            return f"barcode {barcode} already belongs to {owner} in Odoo"
        return None

    for p in products:
        problems: list[str] = []
        group = _category_group(p.sku)
        categ = (
            [learned[group]]
            if group in learned
            else categories.get(_category_key(p.category or ""), [])
        )
        if len(categ) != 1:
            problems.append(
                f"no Odoo category for {group} products: none of the existing ones is "
                f"clearly used, and the sheet's {p.category!r} has {len(categ)} matches"
            )
        if (bad := barcode_problem(p.sku, p.barcode)) is not None:
            problems.append(bad)
        kit = parts_of.get(p.sku, [])
        if p.cartons_per_item > 1 and not kit:
            problems.append(
                f"{p.cartons_per_item} cartons per item but no parts in the multibox tab"
            )
        elif kit and sum(x.qty for x in kit) != p.cartons_per_item:
            problems.append(
                f"{p.cartons_per_item} cartons per item but {sum(x.qty for x in kit)} "
                "boxes in the multibox tab"
            )

        record = existing.get(p.sku)
        values = {
            "name": p.name,
            "default_code": p.sku,
            "barcode": p.barcode or False,
            "categ_id": categ[0] if len(categ) == 1 else False,
            "standard_price": p.product_cost or p.factory_cost or 0.0,
            "type": "consu",
            "is_storable": True,
            "sale_ok": True,
            "purchase_ok": True,
            "volume": p.volume_cbm or 0.0,
        }
        product_status, note = _status(record, held(p.sku, StepKind.PRODUCT), problems)
        steps.append(
            Step(
                StepKind.PRODUCT,
                p.sku,
                product_status,
                p.name,
                values,
                note,
                record["id"] if record else None,
            )
        )
        blocked = product_status == Status.QUESTION

        # Kit parts: one product per box, not sold or bought on their own. The
        # kit's cost is split over the boxes so receipts value them sensibly.
        share = (p.product_cost or p.factory_cost or 0.0) / max(1, sum(x.qty for x in kit))
        for part in kit:
            part_record = existing.get(part.part_sku)
            part_problems = [bad] if (bad := barcode_problem(part.part_sku, part.barcode)) else []
            if blocked:
                part_problems.append(f"waits for {p.sku}")
            status, note = _status(
                part_record,
                held(part.part_sku, StepKind.PART) or held(p.sku, StepKind.PART),
                part_problems,
            )
            steps.append(
                Step(
                    StepKind.PART,
                    part.part_sku,
                    status,
                    f"{part.name} ({part.box} of {p.sku})",
                    {
                        "name": part.name,
                        "default_code": part.part_sku,
                        "barcode": part.barcode or False,
                        "categ_id": part_category or values["categ_id"],
                        "standard_price": round(share, 2),
                        "type": "consu",
                        "is_storable": True,
                        "sale_ok": False,
                        "purchase_ok": False,
                    },
                    note,
                    part_record["id"] if part_record else None,
                )
            )

        if kit:
            bom_problems = [] if has_mrp else ["Manufacturing (mrp) is not installed"]
            if blocked:
                bom_problems.append(f"waits for {p.sku}")
            bom = None
            if record and has_mrp:
                boms = await odoo.search_read(
                    "mrp.bom",
                    [["product_tmpl_id", "=", record["id"]], ["type", "=", "phantom"]],
                    ["id"],
                    limit=1,
                )
                bom = boms[0] if boms else None
            status, note = _status(bom, held(p.sku, StepKind.KIT_BOM), bom_problems)
            steps.append(
                Step(
                    StepKind.KIT_BOM,
                    p.sku,
                    status,
                    f"{p.short_name or p.name}: kit of "
                    + " + ".join(f"{x.qty} × {x.box or x.part_sku}" for x in kit),
                    note=note,
                    odoo_id=bom["id"] if bom else None,
                    components=[(x.part_sku, x.qty) for x in kit],
                )
            )

        if p.supplier_ref and p.factory_cost is not None:
            line = None
            if record and vendor_id:
                lines = await odoo.search_read(
                    "product.supplierinfo",
                    [
                        ["partner_id", "=", vendor_id],
                        ["product_tmpl_id", "=", record["id"]],
                        ["product_code", "=", p.supplier_ref],
                    ],
                    ["id"],
                    limit=1,
                )
                line = lines[0] if lines else None
            vp_problems = [] if vendor_id else [f"vendor {vendor_name!r} not found"]
            if blocked:
                vp_problems.append(f"waits for {p.sku}")
            status, note = _status(line, held(p.sku, StepKind.VENDOR_PRICE), vp_problems)
            steps.append(
                Step(
                    StepKind.VENDOR_PRICE,
                    p.sku,
                    status,
                    f"{p.short_name or p.name}: {p.supplier_ref} at {p.factory_cost:.2f} {currency}",
                    {
                        "partner_id": vendor_id or False,
                        "product_code": p.supplier_ref,
                        "product_name": p.short_name,
                        "price": p.factory_cost,
                        "currency_id": currency_id or False,
                        "min_qty": 0.0,
                    },
                    note,
                    line["id"] if line else None,
                )
            )

        if p.items_per_carton > 1:
            # Odoo 19 keeps packagings as units ("Pack 2.00" = 2 Units) linked on
            # the product's Packagings field (uom_ids).
            n = float(p.items_per_carton)
            pk_problems = [] if units_id else ["no 'Units' unit of measure in Odoo"]
            if blocked:
                pk_problems.append(f"waits for {p.sku}")
            linked = None
            if record and units_id:
                pack_uoms = await _pack_uoms(odoo, units_id, n)
                tmpl = await odoo.search_read(
                    "product.template", [["id", "=", record["id"]]], ["uom_ids"]
                )
                on_product = set(tmpl[0].get("uom_ids") or []) if tmpl else set()
                linked = next(({"id": u} for u in pack_uoms if u in on_product), None)
            status, note = _status(linked, held(p.sku, StepKind.PACKAGING), pk_problems)
            steps.append(
                Step(
                    StepKind.PACKAGING,
                    p.sku,
                    status,
                    f"{p.short_name or p.name}: {p.items_per_carton} per carton",
                    {"qty": n, "units_id": units_id},
                    note,
                    linked["id"] if linked else None,
                )
            )

    return UploadPlan(vendor_id, currency_id, steps, questions)


def _status(
    record: dict[str, Any] | None, held: str | None, problems: list[str]
) -> tuple[Status, str]:
    if record:
        return Status.EXISTS, ""
    if held:
        return Status.QUESTION, held
    if problems:
        return Status.QUESTION, "; ".join(problems)
    return Status.CREATE, ""


async def apply_plan(odoo: Odoo, plan: UploadPlan, *, run_id: str) -> list[Step]:
    """Write the plan's ``create`` steps and return them with their new ids.

    Every lookup is repeated just before its create, so a plan that is stale or
    applied twice creates nothing twice: a record found then is reported as existing.
    """
    note = f"Created by Pablo (purchasing agent), run {run_id}."
    done: list[Step] = []
    todo = sorted(plan.by_status(Status.CREATE), key=lambda s: ORDER.index(s.kind))

    for step in todo:
        if step.kind in (StepKind.PRODUCT, StepKind.PART):
            found = await _templates_by_code(odoo, [step.sku])
            if step.sku in found:
                step.status, step.odoo_id = Status.EXISTS, found[step.sku]["id"]
            else:
                [new_id] = await odoo.call("product.template", "create", vals_list=[step.values])
                step.odoo_id = new_id
                await _note(odoo, "product.template", new_id, note)
            done.append(step)
            continue

        templates = await _templates_by_code(odoo, [step.sku])
        if step.sku not in templates:
            step.status, step.note = Status.QUESTION, f"{step.sku} is not in Odoo"
            done.append(step)
            continue
        tmpl_id = templates[step.sku]["id"]

        if step.kind == StepKind.VENDOR_PRICE:
            domain = [
                ["partner_id", "=", step.values["partner_id"]],
                ["product_tmpl_id", "=", tmpl_id],
                ["product_code", "=", step.values["product_code"]],
            ]
            values = {**step.values, "product_tmpl_id": tmpl_id}
            model = "product.supplierinfo"
        elif step.kind == StepKind.KIT_BOM:
            variants = await _variant_ids(odoo, [code for code, _ in step.components])
            missing = [code for code, _ in step.components if code not in variants]
            if missing:
                step.status, step.note = Status.QUESTION, "parts missing: " + ", ".join(missing)
                done.append(step)
                continue
            domain = [["product_tmpl_id", "=", tmpl_id], ["type", "=", "phantom"]]
            values = {
                "product_tmpl_id": tmpl_id,
                "type": "phantom",
                "product_qty": 1.0,
                "bom_line_ids": [
                    [0, 0, {"product_id": variants[code], "product_qty": float(qty)}]
                    for code, qty in step.components
                ],
            }
            model = "mrp.bom"
        else:  # packaging: reuse the "Pack N" unit, or make one, and link it
            n, units_id = step.values["qty"], step.values["units_id"]
            pack_uoms = await _pack_uoms(odoo, units_id, n)
            if pack_uoms:
                uom_id = pack_uoms[0]
            else:
                [uom_id] = await odoo.call(
                    "uom.uom",
                    "create",
                    vals_list=[
                        {"name": f"Pack {n:.2f}", "relative_factor": n, "relative_uom_id": units_id}
                    ],
                )
            tmpl = await odoo.search_read("product.template", [["id", "=", tmpl_id]], ["uom_ids"])
            if uom_id in set(tmpl[0].get("uom_ids") or []):
                step.status, step.odoo_id = Status.EXISTS, uom_id
            else:
                await odoo.call(
                    "product.template", "write", ids=[tmpl_id], vals={"uom_ids": [[4, uom_id]]}
                )
                step.odoo_id = uom_id
                await _note(odoo, "product.template", tmpl_id, f"{note} Added {step.summary}.")
            done.append(step)
            continue

        found_ids = await odoo.search_read(model, domain, ["id"], limit=1)
        if found_ids:
            step.status, step.odoo_id = Status.EXISTS, found_ids[0]["id"]
        else:
            [step.odoo_id] = await odoo.call(model, "create", vals_list=[values])
            await _note(
                odoo, "product.template", tmpl_id, f"{note} Added {step.kind}: {step.summary}"
            )
        done.append(step)
    return done


async def _pack_uoms(odoo: Odoo, units_id: int, n: float) -> list[int]:
    """Units of measure that hold ``n`` Units: the packagings for cartons of ``n``."""
    found = await odoo.search_read(
        "uom.uom",
        [["relative_uom_id", "=", units_id], ["relative_factor", "=", n]],
        ["id"],
    )
    return [r["id"] for r in found]


async def _note(odoo: Odoo, model: str, record_id: int, body: str) -> None:
    await odoo.call(model, "message_post", ids=[record_id], body=body)
