"""The morning status: one line of verdict per project, then what needs attention."""

from __future__ import annotations

from datetime import date
from typing import Any

HEALTH = {"on_track": "on track", "at_risk": "at risk", "late": "late", None: "no status"}


def short(task: dict[str, Any]) -> str:
    """'Cortinas / Manufactura' from 'S01371 – Cliente / Cortinas / Manufactura'."""
    parts = task["name"].split(" / ")
    return " / ".join(parts[-2:]) if len(parts) > 2 else task["name"]


def _day(iso: str | None) -> str:
    if not iso:
        return "?"
    d = date.fromisoformat(iso[:10])
    return f"{d.day} {d.strftime('%b')}"


def verdict(project: dict[str, Any]) -> str:
    slip = project.get("slip_days")
    end = ""
    if project.get("forecast_end"):
        end = f", heading for {_day(project['forecast_end'])}"
    if project.get("promised_end"):
        end += f", promised {_day(project['promised_end'])}"
    if slip and slip > 0:
        end += f" ({slip} day{'s' if slip != 1 else ''} late)"
    progress = project.get("progress") or {}
    return (
        f"{project['name']}: {HEALTH.get(project.get('health'), 'no status')}, "
        f"{progress.get('done', 0)} of {progress.get('total', 0)} tasks done{end}."
    )


RANK = {"late": 0, "at_risk": 1, "on_track": 2}


def worst_first(snapshots: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Late projects first, then at risk, then on track; the most days late first."""
    return sorted(
        snapshots, key=lambda p: (RANK.get(p.get("health") or "", 3), -(p.get("slip_days") or 0))
    )


def project_lines(project: dict[str, Any]) -> list[str]:
    lines = [verdict(project)]
    if project.get("late"):
        lines.append("  Late: " + "; ".join(short(t) for t in project["late"][:6]))
    if project.get("unscheduled"):
        lines.append(
            "  Ready, no dates: " + "; ".join(short(t) for t in project["unscheduled"][:6])
        )
    if project.get("next_7_days"):
        lines.append("  This week: " + "; ".join(short(t) for t in project["next_7_days"][:6]))
    return lines


def status_text(snapshots: list[dict[str, Any]]) -> str:
    if not snapshots:
        return "There are no active projects."
    late = sum(1 for p in snapshots if (p.get("slip_days") or 0) > 0 or p.get("health") == "late")
    head = f"{len(snapshots)} active project{'s' if len(snapshots) != 1 else ''}"
    head += f", {late} behind." if late else ", none behind."
    lines = [line for p in worst_first(snapshots) for line in project_lines(p)]
    return "\n".join([head, "", *lines])


def status_card(snapshots: list[dict[str, Any]], odoo_url: str) -> dict[str, Any]:
    return {
        "type": "project_status",
        "projects": [
            {
                "id": p["id"],
                "name": p["name"],
                "customer": p.get("customer"),
                "health": p.get("health"),
                "progress": p.get("progress") or {"done": 0, "total": 0},
                "promised_end": p.get("promised_end"),
                "forecast_end": p.get("forecast_end"),
                "slip_days": p.get("slip_days"),
                "late": [short(t) for t in p.get("late", [])],
                "unscheduled": [short(t) for t in p.get("unscheduled", [])],
                "next": [short(t) for t in p.get("next_7_days", [])],
                "url": f"{odoo_url}/odoo/project/{p['id']}",
            }
            for p in worst_first(snapshots)
        ],
    }
