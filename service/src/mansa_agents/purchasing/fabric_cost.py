"""What external fabric really costs each product, worked out from the documents.

The sheet's "fabric amount" and "fabric cost" are only someone's entry. The
real cost comes from four documents:

* the factory's fabric consumption per product (how much one chair uses);
* the fabric supplier's order or invoice: how much of each fabric was sent to
  which factory, at what price;
* the fabric's shipping invoice;
* the import duties paid on the fabric.

Shipping is spread over every unit in the shipment, as the sheet's external
fabrics tab does ("Cost / unit"); duties are spread by value, since they are
charged on value. That gives a landed cost per metre (or square foot) of each
fabric, and a product's fabric cost is its consumption times that cost.

Products are charged only for what they use. Fabric sent but not used
(leftover) stays as stock at its landed cost, unless Gabriel says otherwise
for that fabric: sometimes the factory uses the leftover, or it is cut in
shapes nothing else can use. Pablo asks about each fabric with leftover
(``FabricCosting.leftover_questions``) and passes the ones to spread over the
products in ``absorb_leftover``.
"""

from __future__ import annotations

from collections import defaultdict
from collections.abc import Collection
from dataclasses import dataclass, field

MONEY_TOLERANCE = 0.01


@dataclass(frozen=True)
class FabricLine:
    """One fabric on the fabric supplier's order."""

    fabric: str  # Mansa fabric code, such as "dgo-crm" or "lthr-ox-spice"
    unit: str  # "m" or "sqf"
    unit_price: float
    sent_to: dict[str, float]  # factory supplier id ("S4") → quantity sent there


@dataclass(frozen=True)
class FabricShipment:
    """One fabric supplier's order and the charges that came with it."""

    vendor: str
    lines: list[FabricLine]
    shipping: float = 0.0
    duties: float = 0.0
    other: float = 0.0  # by value too: bank fees, inspection, and so on


@dataclass(frozen=True)
class Consumption:
    """The factory's figure for one product: how much of a fabric one piece uses."""

    sku: str
    fabric: str
    per_piece: float
    unit: str


@dataclass
class LandedFabric:
    fabric: str
    unit: str
    unit_price: float
    shipping_per_unit: float
    charges_per_unit: float
    sent: float

    @property
    def landed_per_unit(self) -> float:
        return self.unit_price + self.shipping_per_unit + self.charges_per_unit


@dataclass
class ProductFabricCost:
    sku: str
    fabric: str
    per_piece: float
    unit: str
    landed_per_unit: float
    pieces: float

    @property
    def per_product(self) -> float:
        return round(self.per_piece * self.landed_per_unit, 2)


@dataclass
class FabricCosting:
    fabrics: dict[str, LandedFabric]
    products: list[ProductFabricCost]
    leftover: dict[str, float]  # fabric → quantity sent to the factory but not used
    problems: list[str] = field(default_factory=list)

    def leftover_questions(self) -> list[str]:
        """One question per fabric with leftover: keep it as stock, or charge it to the products?"""
        out = []
        for code, qty in self.leftover.items():
            fabric = self.fabrics[code]
            value = qty * fabric.landed_per_unit
            users = sorted({p.sku for p in self.products if p.fabric == code})
            out.append(
                f"{code}: {qty:g} {fabric.unit} left over at the factory, worth "
                f"{value:,.2f} at landed cost. Keep it as stock and charge {', '.join(users)} "
                "only for what they use, or spread its cost over them (for example if the "
                "factory keeps it or the pieces cannot be used)?"
            )
        return out

    def cost_of(self, sku: str) -> float:
        return round(sum(p.per_product for p in self.products if p.sku == sku), 2)


def landed_fabrics(shipment: FabricShipment) -> dict[str, LandedFabric]:
    """Landed cost per unit of each fabric in one shipment."""
    total_units = sum(sum(line.sent_to.values()) for line in shipment.lines)
    total_value = sum(line.unit_price * sum(line.sent_to.values()) for line in shipment.lines)
    shipping = shipment.shipping / total_units if total_units else 0.0
    charges_rate = (shipment.duties + shipment.other) / total_value if total_value else 0.0
    return {
        line.fabric: LandedFabric(
            fabric=line.fabric,
            unit=line.unit,
            unit_price=line.unit_price,
            shipping_per_unit=shipping,
            charges_per_unit=line.unit_price * charges_rate,
            sent=sum(line.sent_to.values()),
        )
        for line in shipment.lines
    }


def cost_fabrics(
    shipments: list[FabricShipment],
    consumption: list[Consumption],
    quantities: dict[str, float],
    *,
    factory: str,
    absorb_leftover: Collection[str] = (),
) -> FabricCosting:
    """Fabric cost per product for one factory's order.

    ``quantities`` is how many of each SKU the order buys (from the PI).
    ``absorb_leftover`` names the fabrics whose leftover is charged to the
    products that use them; all other leftover stays as stock.
    """
    fabrics: dict[str, LandedFabric] = {}
    sent_here: dict[str, float] = defaultdict(float)
    for shipment in shipments:
        for code, fabric in landed_fabrics(shipment).items():
            fabrics[code] = fabric
        for line in shipment.lines:
            sent_here[line.fabric] += line.sent_to.get(factory, 0.0)

    problems: list[str] = []
    used: dict[str, float] = defaultdict(float)
    products: list[ProductFabricCost] = []
    for c in consumption:
        landed = fabrics.get(c.fabric)
        if landed is None:
            problems.append(f"{c.sku}: no fabric order found for {c.fabric}.")
            continue
        if c.unit != landed.unit:
            problems.append(
                f"{c.sku}: consumption is in {c.unit} but {c.fabric} was bought in {landed.unit}."
            )
            continue
        pieces = quantities.get(c.sku, 0.0)
        used[c.fabric] += c.per_piece * pieces
        products.append(
            ProductFabricCost(c.sku, c.fabric, c.per_piece, c.unit, landed.landed_per_unit, pieces)
        )

    leftover: dict[str, float] = {}
    for code, need in used.items():
        have = sent_here.get(code, 0.0)
        if need - have > 1e-6:
            problems.append(
                f"{code}: the order needs {need:g} {fabrics[code].unit} but only {have:g} were "
                f"sent to {factory}."
            )
        elif have - need > 1e-6:
            leftover[code] = round(have - need, 3)

    # Charge everything sent to this factory to the products that use it.
    for p in products:
        need = used[p.fabric]
        if p.fabric in absorb_leftover and need:
            p.landed_per_unit *= max(sent_here[p.fabric], need) / need

    return FabricCosting(fabrics, products, leftover, problems)
