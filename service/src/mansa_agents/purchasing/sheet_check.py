"""Checks the purchasing sheet's rows and proposes a fix for each problem it finds.

Pablo runs this before anything goes to Odoo. Each ``Fix`` names a cell (row
and column), what it holds, what Pablo proposes and why. Gabriel accepts or
rejects each one; Pablo only writes the accepted ones. A fix with no proposed
value is a question: the rule saw a problem but cannot tell the right answer.

Rules here are plain code. Spelling and wording in names and descriptions are
left to Claude (``claude/typos.py``), which proposes fixes in the same shape.
"""

from __future__ import annotations

import difflib
import itertools
import re
from collections import Counter, defaultdict
from collections.abc import Iterable, Mapping, Sequence
from dataclasses import dataclass, field

from ..claude.schemas import OrderLine, PurchaseOrderExtraction
from .catalog import KitPart
from .fabric_cost import FabricCosting
from .plan import split_vendor_code
from .sizes import size_mm

DIMENSION_TOLERANCE_MM = 5.0
MONEY_TOLERANCE = 0.01

# The noun a product's name should carry, by SKU prefix. The first is proposed.
NOUNS: dict[str, tuple[str, ...]] = {
    "lchr": ("Lounge Chair",),
    "otto": ("Ottoman", "Stool", "Pouf"),
    "dchr": ("Dining Chair",),
    "stool": ("Stool",),
    "nstd": ("Bedside", "Nightstand"),
    "stbl": ("Side Table", "End Table"),
    "ctbl": ("Coffee Table",),
    "dtbl": ("Dining Table",),
    "bed": ("Bed",),
}


@dataclass(frozen=True)
class SheetRow:
    """One row of the products tab: its 1-based row number and its cells by header."""

    number: int
    cells: dict[str, str]

    def get(self, column: str) -> str:
        return (self.cells.get(column) or "").strip()

    @property
    def sku(self) -> str:
        return self.get("sku")


def rows_from_values(
    header: Sequence[str], rows: Sequence[Sequence[str]], first_row: int = 2
) -> list[SheetRow]:
    out = []
    for offset, values in enumerate(rows):
        cells = {h.strip(): (values[i] if i < len(values) else "") for i, h in enumerate(header)}
        if cells.get("sku", "").strip():
            out.append(SheetRow(first_row + offset, cells))
    return out


@dataclass(frozen=True)
class Fix:
    rule: str
    sku: str
    row: int
    column: str
    current: str
    proposed: str | None
    reason: str
    tab: str = "products"  # the purchasing sheet's tab the cell is on

    @property
    def is_question(self) -> bool:
        return self.proposed is None

    def text(self) -> str:
        change = (
            f"{self.current!r} → {self.proposed!r}"
            if self.proposed is not None
            else f"{self.current!r} (no fix proposed)"
        )
        return f"Row {self.row} {self.sku}, {self.column}: {change}. {self.reason}"


@dataclass
class Vocabulary:
    """What the whole sheet says is normal: category spellings, barcodes in use."""

    categories: Counter[str] = field(default_factory=Counter)
    category_of_subcategory: dict[str, Counter[str]] = field(
        default_factory=lambda: defaultdict(Counter)
    )
    barcode_owner: dict[str, str] = field(default_factory=dict)

    @classmethod
    def from_rows(cls, rows: Iterable[SheetRow]) -> Vocabulary:
        vocab = cls()
        for row in rows:
            category, sub = row.get("Category"), row.get("Subcategory")
            if category:
                vocab.categories[category] += 1
                if sub:
                    vocab.category_of_subcategory[sub][category] += 1
            if row.get("barcode"):
                vocab.barcode_owner.setdefault(row.get("barcode"), row.sku)
        return vocab


@dataclass(frozen=True)
class DocumentLine:
    """What an order document says about one SKU, once lined up with the sheet."""

    code: str | None
    size_mm: tuple[float, float, float] | None
    unit_price: float | None
    text: str
    quantity: float | None = None


def _norm(text: str) -> str:
    return " ".join(re.sub(r"[^a-z0-9#]+", " ", text.lower()).split())


def _abbrev(token: str) -> str:
    """'pink' → 'PN', 'ylw' → 'YL': first letter and first consonant after it."""
    token = token.upper()
    rest = [c for c in token[1:] if c.isalpha() and c not in "AEIOU"]
    return token[:1] + (rest[0] if rest else token[1:2])


def _cm(dims: tuple[float, float, float]) -> str:
    return " x ".join(f"{d / 10:g}" for d in dims)


def _replace_ci(text: str, old: str, new: str) -> str | None:
    pattern = re.compile(re.escape(old), re.IGNORECASE)
    return pattern.sub(new, text, count=1) if pattern.search(text) else None


def _fix(rule: str, row: SheetRow, column: str, proposed: str | None, reason: str) -> Fix:
    return Fix(rule, row.sku, row.number, column, row.get(column), proposed, reason)


def check_rows(
    rows: list[SheetRow],
    *,
    vocabulary: Vocabulary | None = None,
    parts: Sequence[KitPart] = (),
    document: dict[str, DocumentLine] | None = None,
) -> list[Fix]:
    """Every problem found in ``rows``, with a proposed fix where the rules can tell one.

    ``vocabulary`` comes from the whole sheet (defaults to these rows alone).
    ``document`` is what the order document says per SKU (see ``document_lines``).
    """
    vocab = vocabulary or Vocabulary.from_rows(rows)
    document = document or {}
    fixes: list[Fix] = []
    fixes += _duplicates(rows, vocab)
    fixes += _categories(rows, vocab)
    fixes += _names(rows)
    fixes += _supplier_refs(rows, document)
    fixes += _sizes(rows, document)
    fixes += _costs(rows, document)
    fixes += _cartons(rows, parts)
    fixes += _external_fabric(rows)
    return fixes


def _duplicates(rows: list[SheetRow], vocab: Vocabulary) -> list[Fix]:
    out: list[Fix] = []
    seen_sku: set[str] = set()
    for row in rows:
        if row.sku in seen_sku:
            out.append(_fix("duplicate_sku", row, "sku", None, "This SKU is on an earlier row."))
        seen_sku.add(row.sku)

    first_owner: dict[str, SheetRow] = {}
    for row in rows:
        barcode = row.get("barcode")
        if not barcode:
            out.append(_fix("missing_barcode", row, "barcode", None, "No barcode."))
            continue
        owner = first_owner.get(barcode)
        owner_sku = owner.sku if owner else vocab.barcode_owner.get(barcode, row.sku)
        if owner is None and owner_sku == row.sku:
            first_owner[barcode] = row
            continue
        out.append(
            _fix(
                "duplicate_barcode",
                row,
                "barcode",
                _barcode_for(barcode, owner_sku, row.sku),
                f"The same barcode is on {owner_sku}; Odoo refuses duplicate barcodes.",
            )
        )
    return out


def _barcode_for(barcode: str, owner_sku: str, sku: str) -> str | None:
    """Swap the abbreviation of the SKU part that differs, if the barcode shows it once."""
    a, b = owner_sku.split("-"), sku.split("-")
    if len(a) != len(b):
        return None
    diff = [(x, y) for x, y in zip(a, b, strict=True) if x != y]
    if len(diff) != 1:
        return None
    old, new = _abbrev(diff[0][0]), _abbrev(diff[0][1])
    if barcode.count(old) != 1:
        return None
    # Replace the last occurrence: the variant part comes at the end.
    i = barcode.rfind(old)
    return barcode[:i] + new + barcode[i + len(old) :]


def _categories(rows: list[SheetRow], vocab: Vocabulary) -> list[Fix]:
    out: list[Fix] = []
    usual = [c for c, n in vocab.categories.items() if n >= 3]
    for row in rows:
        category, sub = row.get("Category"), row.get("Subcategory")
        if sub and not row.sku.startswith(sub + "-"):
            out.append(
                _fix(
                    "subcategory_prefix",
                    row,
                    "Subcategory",
                    row.sku.split("-")[0],
                    "The subcategory should be the SKU's prefix.",
                )
            )
        if not category or (category in usual and not _rarer_spelling(category, vocab)):
            continue
        expected = vocab.category_of_subcategory.get(sub)
        common = expected.most_common(1)[0][0] if expected else None
        if common and common in usual:
            proposed: str | None = common
        else:
            close = difflib.get_close_matches(category.lower(), usual, n=1, cutoff=0.6)
            proposed = close[0] if close else None
        out.append(
            _fix(
                "category_spelling",
                row,
                "Category",
                proposed,
                f"{category!r} is not one of the sheet's categories"
                + (f"; {sub} products are {common!r}" if common else "")
                + ".",
            )
        )
    return out


def _rarer_spelling(category: str, vocab: Vocabulary) -> bool:
    """True when a near-identical spelling is used far more often ('setaing' vs 'seating')."""
    n = vocab.categories[category]
    for other, m in vocab.categories.items():
        if other == category or m < 3 * n:
            continue
        a, b = _norm(category).replace(" ", ""), _norm(other).replace(" ", "")
        if a == b or difflib.SequenceMatcher(None, a, b).ratio() >= 0.8:
            return True
    return False


def _siblings(rows: list[SheetRow]) -> dict[str, list[SheetRow]]:
    groups: dict[str, list[SheetRow]] = defaultdict(list)
    for row in rows:
        parent = row.get("parent product")
        if parent:
            groups[parent].append(row)
    return groups


def _names(rows: list[SheetRow]) -> list[Fix]:
    out: list[Fix] = []
    groups = _siblings(rows)
    for row in rows:
        name = row.get("name")
        if not name:
            out.append(_fix("missing_name", row, "name", None, "No name."))
            continue
        siblings = [r for r in groups.get(row.get("parent product"), []) if r is not row]
        out += _name_noun(row, name, rows, siblings)
        out += _name_material(row, name, siblings)
    return out


def _name_noun(
    row: SheetRow, name: str, rows: list[SheetRow], siblings: list[SheetRow]
) -> list[Fix]:
    nouns = NOUNS.get(row.sku.split("-")[0])
    if not nouns or any(n.lower() in name.lower() for n in nouns):
        return []
    wrong = next(
        (
            n
            for p, ns in NOUNS.items()
            for n in ns
            if p != row.sku.split("-")[0] and n.lower() in name.lower()
        ),
        None,
    )
    # Prefer the noun as written by a sibling of the same model, such as "Lounge Chair".
    model = row.sku.split("-")[0] + "-" + row.sku.split("-")[1] if "-" in row.sku else ""
    written = next(
        (
            n
            for r in rows
            if r is not row and r.sku.startswith(model + "-")
            for n in nouns
            if n.lower() in r.get("name").lower()
        ),
        nouns[0],
    )
    proposed = _replace_ci(name, wrong, written) if wrong else None
    return [
        _fix(
            "name_noun",
            row,
            "name",
            proposed,
            f"A {row.sku.split('-')[0]} product's name should say {written!r}"
            + (f", not {wrong!r}" if wrong else "")
            + ".",
        )
    ]


def _name_material(row: SheetRow, name: str, siblings: list[SheetRow]) -> list[Fix]:
    fabric = row.get("fabric name")
    if not fabric:
        return []
    words = [w for w in _norm(fabric).split() if w not in {"leather", "fabric", "with"}]
    if all(w in _norm(name) for w in words):
        return []
    # A sibling's fabric written in this name: the row was copied and not updated.
    for sib in siblings:
        other = sib.get("fabric name")
        if other and other.lower() != fabric.lower():
            proposed = _replace_ci(name, other, fabric)
            if proposed:
                return [
                    _fix(
                        "name_material",
                        row,
                        "name",
                        proposed,
                        f"The name has {sib.sku}'s material ({other}), but this row's fabric is "
                        f"{fabric}.",
                    )
                ]
    return []


def _supplier_refs(rows: list[SheetRow], document: dict[str, DocumentLine]) -> list[Fix]:
    out: list[Fix] = []
    by_ref: dict[tuple[str, str], list[SheetRow]] = defaultdict(list)
    for row in rows:
        ref = " ".join(row.get("supplier ref").upper().split())
        if not ref:
            out.append(
                _fix(
                    "missing_supplier_ref",
                    row,
                    "supplier ref",
                    document[row.sku].code if row.sku in document else None,
                    "No supplier code.",
                )
            )
            continue
        by_ref[(row.get("supplier"), ref)].append(row)
        code = document.get(row.sku, DocumentLine(None, None, None, "")).code
        if code and " ".join(code.upper().split()) != ref:
            out.append(
                _fix(
                    "supplier_ref",
                    row,
                    "supplier ref",
                    code,
                    f"The order document has {code} for this product.",
                )
            )
    for (_, ref), shared in by_ref.items():
        if len(shared) < 2:
            continue
        for row in shared:
            if row.sku in document and document[row.sku].code:
                continue  # already proposed from the document above
            out.append(
                _fix(
                    "shared_supplier_ref",
                    row,
                    "supplier ref",
                    None,
                    f"{len(shared)} SKUs share {ref}; add the finish suffix (F1, F2…) so the "
                    "code names one product.",
                )
            )
    return out


def _sizes(rows: list[SheetRow], document: dict[str, DocumentLine]) -> list[Fix]:
    out: list[Fix] = []
    groups = _siblings(rows)
    for row in rows:
        mine = size_mm(row.get("Product Dimensions"), "cm")
        doc = document.get(row.sku)
        if mine and doc and doc.size_mm:
            if any(
                abs(a - b) > DIMENSION_TOLERANCE_MM for a, b in zip(mine, doc.size_mm, strict=True)
            ):
                out.append(
                    _fix(
                        "size",
                        row,
                        "Product Dimensions",
                        _cm(doc.size_mm),
                        f"The order document has {_cm(doc.size_mm)} cm.",
                    )
                )
            continue
        # Without a document: finishes of one model should share one size.
        sizes = Counter(
            s
            for r in groups.get(row.get("parent product"), [])
            if (s := size_mm(r.get("Product Dimensions"), "cm"))
        )
        if mine and len(sizes) > 1:
            top, n = sizes.most_common(1)[0]
            clear = n > sum(sizes.values()) / 2
            if mine != top or not clear:
                out.append(
                    _fix(
                        "sibling_size",
                        row,
                        "Product Dimensions",
                        _cm(top) if clear and mine != top else None,
                        "Finishes of the same model have different sizes in the sheet.",
                    )
                )
    return out


def _money(text: str) -> float | None:
    cleaned = text.replace("$", "").replace(",", "").strip()
    try:
        return float(cleaned) if cleaned else None
    except ValueError:
        return None


def _costs(rows: list[SheetRow], document: dict[str, DocumentLine]) -> list[Fix]:
    out: list[Fix] = []
    for row in rows:
        factory = _money(row.get("factory cost"))
        doc = document.get(row.sku)
        if factory is None:
            out.append(
                _fix(
                    "missing_cost",
                    row,
                    "factory cost",
                    f"${doc.unit_price:,.2f}" if doc and doc.unit_price is not None else None,
                    "No factory cost.",
                )
            )
            continue
        if doc and doc.unit_price is not None and abs(doc.unit_price - factory) > MONEY_TOLERANCE:
            out.append(
                _fix(
                    "price",
                    row,
                    "factory cost",
                    f"${doc.unit_price:,.2f}",
                    f"The order document prices it at {doc.unit_price:,.2f}. Check with the "
                    "supplier before changing it if the document looks wrong.",
                )
            )
        amount, per_unit = _money(row.get("fabric amount")), _money(row.get("fabric cost"))
        total = _money(row.get("Product Cost"))
        if total is not None:
            expected = round(factory + (amount or 0) * (per_unit or 0), 2)
            if abs(expected - total) > MONEY_TOLERANCE:
                out.append(
                    _fix(
                        "product_cost",
                        row,
                        "Product Cost",
                        f"${expected:,.2f}",
                        "Product cost should be the factory cost plus fabric amount × fabric cost.",
                    )
                )
    return out


def _flag(text: str) -> bool | None:
    value = text.strip().upper()
    return (
        True if value in {"TRUE", "YES", "1"} else False if value in {"FALSE", "NO", "0"} else None
    )


def _external_fabric(rows: list[SheetRow]) -> list[Fix]:
    """The "External fabric" flag against the fabric amount and cost it needs.

    A blank flag is not an error here: Pablo asks about those products in the
    external materials step, since the sheet often has no answer yet.
    """
    out: list[Fix] = []
    for row in rows:
        flag = _flag(row.get("External fabric"))
        amount, cost = _money(row.get("fabric amount")), _money(row.get("fabric cost"))
        if flag and not (amount and cost):
            missing = " and ".join(
                c for c, v in (("fabric amount", amount), ("fabric cost", cost)) if not v
            )
            out.append(
                _fix(
                    "external_fabric_incomplete",
                    row,
                    "fabric amount" if not amount else "fabric cost",
                    None,
                    f"Marked as external fabric, but the {missing} is missing, so the "
                    "product's cost leaves the fabric out.",
                )
            )
        elif flag is not True and amount and cost:
            out.append(
                _fix(
                    "external_fabric_flag",
                    row,
                    "External fabric",
                    "TRUE",
                    "It has a fabric amount and cost, so the fabric was bought separately.",
                )
            )
    return out


def _cartons(rows: list[SheetRow], parts: Sequence[KitPart]) -> list[Fix]:
    out: list[Fix] = []
    boxes = Counter[str]()
    for part in parts:
        boxes[part.kit_sku] += part.qty
    for row in rows:
        cartons = int(_money(row.get("Cartons per item")) or 1)
        if cartons > 1 and boxes[row.sku] == 0:
            out.append(
                _fix(
                    "multibox_missing",
                    row,
                    "Cartons per item",
                    None,
                    f"{cartons} cartons per item, but the multibox tab has no boxes for it.",
                )
            )
        elif boxes[row.sku] and boxes[row.sku] != cartons:
            out.append(
                _fix(
                    "multibox_count",
                    row,
                    "Cartons per item",
                    str(boxes[row.sku]),
                    f"The multibox tab has {boxes[row.sku]} boxes for it.",
                )
            )
    return out


# Lining a document up with the rows -------------------------------------------------


STOPWORDS = {"and", "with", "the", "for", "fabric", "leather", "finish"}
ASSIGN_MARGIN = 0.1
MAX_GROUP = 8


def _words(text: str) -> list[str]:
    return [w for w in _norm(text).split() if len(w) > 2 and w not in STOPWORDS]


def _score(row: SheetRow, line: OrderLine) -> float:
    """How well a row's fabric and name read like the line's description.

    The fabric name is the most telling part when the row has one; without it
    the whole name counts.
    """
    words = _words(line.description or line.name)
    if not words:
        return 0.0
    name = _similarity(row.get("name"), words)
    if not row.get("fabric name"):
        return name
    return 0.7 * _similarity(row.get("fabric name"), words) + 0.3 * name


def _assign(
    rows: list[SheetRow], indexes: list[int], extraction: PurchaseOrderExtraction
) -> list[tuple[SheetRow, int]]:
    """The one clearly best pairing of a model's finishes with its lines, or nothing."""
    if not rows or not indexes or len(indexes) > len(rows) or len(rows) > MAX_GROUP:
        return []
    if len(rows) == 1:
        return [(rows[0], indexes[0])]
    # Each line takes a different row; rows left over belong to other orders.
    scores = {(r.sku, i): _score(r, extraction.lines[i]) for r in rows for i in indexes}
    totals = sorted(
        (
            (sum(scores[(r.sku, i)] for r, i in zip(pick, indexes, strict=True)), pick)
            for pick in itertools.permutations(rows, len(indexes))
        ),
        key=lambda t: -t[0],
    )
    if totals[0][0] - totals[1][0] < ASSIGN_MARGIN:
        return []
    return list(zip(totals[0][1], indexes, strict=True))


def document_lines(
    extraction: PurchaseOrderExtraction, rows: list[SheetRow]
) -> dict[str, DocumentLine]:
    """Pair document lines with sheet rows, by full code first, then by model code and text.

    When one model code covers several finishes, each line goes to the row whose
    name and fabric read most like the line's description; a row left over takes
    the line left over. Pairings that stay unclear are left out.
    """
    lines = list(enumerate(extraction.lines))

    def key(code: str | None) -> str:
        return " ".join((code or "").upper().split())

    paired: dict[str, int] = {}
    for row in rows:
        ref = key(row.get("supplier ref"))
        exact = [i for i, ln in lines if ref and key(ln.vendor_code) == ref]
        same_ref = [r for r in rows if key(r.get("supplier ref")) == ref]
        if len(exact) == 1 and len(same_ref) == 1 and exact[0] not in paired.values():
            paired[row.sku] = exact[0]

    by_base: dict[str, tuple[list[SheetRow], list[int]]] = defaultdict(lambda: ([], []))
    for row in rows:
        if row.sku not in paired:
            base, _ = split_vendor_code(key(row.get("supplier ref")))
            if base:
                by_base[base][0].append(row)
    for i, ln in lines:
        if i not in paired.values():
            base, _ = split_vendor_code(key(ln.vendor_code))
            if base and base in by_base:
                by_base[base][1].append(i)

    for group_rows, group_lines in by_base.values():
        for row, index in _assign(group_rows, group_lines, extraction):
            paired[row.sku] = index

    out: dict[str, DocumentLine] = {}
    for sku, index in paired.items():
        ln = extraction.lines[index]
        out[sku] = DocumentLine(
            code=ln.vendor_code,
            size_mm=size_mm(ln.size, ln.size_unit),
            unit_price=ln.unit_cost,
            text=" ".join(filter(None, [ln.vendor_code, ln.name, ln.description])),
            quantity=ln.quantity,
        )
    return out


def _similarity(text: str, words: list[str]) -> float:
    """Share of ``words`` found in ``text`` (fuzzy, so 'elmonordic' and 'whit' count)."""
    mine = _norm(text).split()
    hay = "".join(mine)
    score = 0.0
    for w in words:
        if w in hay:
            score += 1
        elif difflib.get_close_matches(w, mine, n=1, cutoff=0.8):
            score += 0.8
    return score / len(words)


def merge_fixes(rule_fixes: Sequence[Fix], typo_fixes: Sequence[Fix]) -> list[Fix]:
    """Rule fixes first; a typo fix is dropped when a rule already fixes the same cell."""
    taken = {(f.row, f.column) for f in rule_fixes}
    return [*rule_fixes, *(f for f in typo_fixes if (f.row, f.column) not in taken)]


UNIT_WORD = {"m": "metre", "m2": "m²", "sqf": "ft²", "yd": "yard"}


def fabric_fixes(
    rows: Sequence[SheetRow],
    costing: FabricCosting,
    widths: Mapping[str, float] | None = None,
) -> list[Fix]:
    """The sheet's fabric amount, fabric cost and Product Cost against the worked-out costing.

    The sheet keeps fabric in roll metres and its cost per metre, as the factory
    and the vendors give them; leather in ft². A fabric costed in m² is turned
    back into metres with its roll width (``widths``, by material sku).
    """
    out: list[Fix] = []
    by_sku = {row.sku: row for row in rows}
    for p in costing.products:
        row = by_sku.get(p.sku)
        if row is None:
            continue
        source = "the factory's consumption figure"
        per_piece, landed_per_unit, unit = p.per_piece, p.landed_per_unit, p.unit
        width = (widths or {}).get(p.fabric)
        if p.unit == "m2" and width:
            per_piece, landed_per_unit, unit = per_piece / width, landed_per_unit * width, "m"
            source += f", in metres of its {width:.2f} m roll"
        # Written to three decimals, and compared at that precision: a value
        # written earlier is not proposed again.
        amount = round(per_piece, 3)
        if abs((_money(row.get("fabric amount")) or 0) - amount) > 0.0005:
            out.append(
                _fix("fabric_amount", row, "fabric amount", f"{amount:g}", f"From {source}.")
            )
        landed = round(landed_per_unit, 2)
        if abs((_money(row.get("fabric cost")) or 0) - landed) > MONEY_TOLERANCE:
            out.append(
                _fix(
                    "fabric_cost",
                    row,
                    "fabric cost",
                    f"${landed:,.2f}",
                    f"Landed cost per {UNIT_WORD.get(unit, unit)} of {p.fabric}: price, "
                    "shipping and duties.",
                )
            )
        if _flag(row.get("External fabric")) is not True:
            out.append(
                _fix(
                    "external_fabric_flag",
                    row,
                    "External fabric",
                    "TRUE",
                    f"It uses {p.fabric}, bought separately.",
                )
            )
        factory = _money(row.get("factory cost"))
        if factory is not None:
            expected = round(factory + costing.cost_of(p.sku), 2)
            if abs((_money(row.get("Product Cost")) or 0) - expected) > MONEY_TOLERANCE:
                out.append(
                    _fix(
                        "product_cost",
                        row,
                        "Product Cost",
                        f"${expected:,.2f}",
                        f"Factory cost {factory:,.2f} plus fabric {costing.cost_of(p.sku):,.2f}.",
                    )
                )
    return out
