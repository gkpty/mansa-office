"""Elizabeth's side of the Mansa Projects module (mansa_projects), over Odoo's JSON-2 API.

Every read and write goes through methods of the module, so the rules (which
tasks may change, what a date change triggers) live in Odoo, with its tests.
See docs/modules/odoo/mansa_projects.md.
"""

from __future__ import annotations

from typing import Any, Protocol


class Odoo(Protocol):
    async def call(self, model: str, method: str, **params: Any) -> Any: ...

    async def search_read(
        self,
        model: str,
        domain: list[Any],
        fields: list[str],
        *,
        limit: int | None = None,
        order: str | None = None,
    ) -> list[dict[str, Any]]: ...


MODULE = "mansa_projects"
# Every project still running: not a template, not marked done in its last update.
ACTIVE = [["is_template", "=", False], ["last_update_status", "!=", "done"]]
ORDER_FIELDS = ["name", "partner_id", "amount_total", "mansa_start_date", "mansa_target_days"]


class ModuleMissingError(Exception):
    """The Odoo Elizabeth talks to does not have the Mansa Projects module."""


async def require_module(odoo: Odoo) -> None:
    found = await odoo.search_read(
        "ir.module.module", [["name", "=", MODULE], ["state", "=", "installed"]], ["id"], limit=1
    )
    if not found:
        raise ModuleMissingError(MODULE)


async def snapshots(odoo: Odoo, project_ids: list[int] | None = None) -> list[dict[str, Any]]:
    """The state of every active project, or of the ones given."""
    if project_ids is None:
        found = await odoo.search_read("project.project", ACTIVE, ["id"], order="date asc")
        project_ids = [p["id"] for p in found]
    if not project_ids:
        return []
    result: list[dict[str, Any]] = await odoo.call(
        "project.project", "mansa_snapshot", ids=project_ids
    )
    return result


async def potential_projects(odoo: Odoo) -> list[dict[str, Any]]:
    """Recent orders with no project yet; those with work on site first."""
    result: list[dict[str, Any]] = await odoo.call("sale.order", "mansa_potential_projects")
    return result


async def find_order(odoo: Odoo, name: str) -> dict[str, Any] | None:
    found = await odoo.search_read("sale.order", [["name", "=ilike", name]], ORDER_FIELDS, limit=1)
    return found[0] if found else None


async def preview(odoo: Odoo, order_id: int) -> dict[str, Any]:
    result: dict[str, Any] = await odoo.call("sale.order", "mansa_preview_project", ids=[order_id])
    return result


async def create_project(odoo: Odoo, order_id: int) -> int:
    action: dict[str, Any] = await odoo.call(
        "sale.order", "action_mansa_create_project", ids=[order_id]
    )
    return int(action["res_id"])


async def apply_updates(
    odoo: Odoo, project_id: int, updates: list[dict[str, Any]]
) -> list[dict[str, Any]]:
    result: list[dict[str, Any]] = await odoo.call(
        "project.project", "mansa_apply_updates", ids=[project_id], updates=updates
    )
    return result


async def record_decision(odoo: Odoo, project_id: int, summary: str, details: str) -> int:
    return int(
        await odoo.call(
            "project.project",
            "mansa_record_decision",
            ids=[project_id],
            summary=summary,
            details=details,
        )
    )
