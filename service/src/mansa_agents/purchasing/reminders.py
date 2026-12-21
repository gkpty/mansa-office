"""When Pablo reminds Gabriel about an order, worked out from the order's state.

Each reminder has a key, so it is sent once. The service checks every open
order a few times a day (main.py) and posts what is due in the order's chat,
and by email when email is set up.
"""

from __future__ import annotations

import datetime as dt
from dataclasses import dataclass
from typing import Any

from ..exchange_rates import parse_day

# Days before (negative after) the expected arrival.
ARRIVAL_STEPS = (
    (14, "arrives in two weeks"),
    (7, "arrives in a week"),
    (2, "arrives in two days"),
    (0, "is due at the port today"),
)
DRAFT_DAYS = 3  # a draft purchase order not confirmed after this many days
BILLS_DAYS = 5  # days after arrival with no real bills yet


@dataclass(frozen=True)
class Reminder:
    key: str
    text: str


def due_reminders(state: dict[str, Any], today: dt.date) -> list[Reminder]:
    """What to remind about today, leaving out what was already sent."""
    order = state.get("po") or {}
    ship = state.get("shipment") or {}
    sent = set(state.get("reminders_sent", []))
    name = order.get("name") or "the order"
    out: list[Reminder] = []

    created = parse_day(order.get("created"))
    if order.get("state") == "draft" and created and (today - created).days >= DRAFT_DAYS:
        out.append(
            Reminder(
                f"draft:{name}",
                f"{name} is still a draft in Odoo, {(today - created).days} days after I "
                "made it. Review it and press Confirm Order when it matches the proforma "
                "invoice, so the receipt and the vendor bill can follow.",
            )
        )

    eta = parse_day(ship.get("eta"))
    if eta and not ship.get("arrived"):
        days = (eta - today).days
        where = ship.get("port_of_discharge") or "the port"
        containers = ", ".join(ship.get("containers") or []) or "the container"
        # Only the nearest step: a check that runs late doesn't send the earlier ones too.
        for before, words in sorted(ARRIVAL_STEPS):
            if days <= before:
                if days >= -2:
                    out.append(
                        Reminder(
                            f"eta{before}:{eta}",
                            f"{containers} for {name} {words} ({eta}, {where}). "
                            + _arrival_todo(before),
                        )
                    )
                break
        if days <= -BILLS_DAYS and not state.get("actual_costs"):
            out.append(
                Reminder(
                    f"bills:{eta}",
                    f"{name} should have arrived on {eta}. When it's in, validate the receipt "
                    "in Odoo and send me the real bills (duties, customs broker, local "
                    "transport, handling) so I can put the actual landed costs on it.",
                )
            )
    return [r for r in out if r.key not in sent]


def _arrival_todo(before: int) -> str:
    if before >= 7:
        return (
            "Make sure the customs broker has the bill of lading, commercial invoice and "
            "packing list, and book the truck to the warehouse."
        )
    if before > 0:
        return (
            "Send me the arrival notice when the forwarder sends it; tell the warehouse "
            "to make room."
        )
    return (
        "When it reaches the warehouse, count it against the packing list and validate "
        "the receipt in Odoo, then send me the bills."
    )
