"""Upload purchasing-sheet rows into Odoo from the command line.

    uv run python -m mansa_agents.purchasing.upload ROWS.json --vendor PMA [--hold HOLD.json]
    uv run python -m mansa_agents.purchasing.upload ROWS.json --vendor PMA --apply

ROWS.json holds the sheet rows: {"products": {"header": [...], "rows": [...]},
"multibox": {"header": [...], "rows": [...]}}. HOLD.json maps a SKU, or
"<sku>:<step>", to the reason it is held back. Without --apply nothing is written.
The Odoo connection comes from ODOO_URL, ODOO_DATABASE and ODOO_API_KEY.
"""

from __future__ import annotations

import argparse
import asyncio
import json
import sys
import uuid
from pathlib import Path
from urllib.parse import urlparse

from ..odoo.client import OdooClient
from ..settings import get_settings
from .catalog import parts_from_rows, products_from_rows
from .odoo_upload import apply_plan, plan_upload


async def main(argv: list[str]) -> int:
    parser = argparse.ArgumentParser(prog="mansa_agents.purchasing.upload")
    parser.add_argument("rows", type=Path)
    parser.add_argument("--vendor", required=True, help="vendor name as it is in Odoo")
    parser.add_argument("--currency", default="USD")
    parser.add_argument("--hold", type=Path)
    parser.add_argument("--apply", action="store_true", help="write the plan to Odoo")
    args = parser.parse_args(argv)

    data = json.loads(args.rows.read_text())
    products = products_from_rows(data["products"]["header"], data["products"]["rows"])
    multibox = data.get("multibox") or {"header": [], "rows": []}
    parts = parts_from_rows(multibox["header"], multibox["rows"])
    hold = json.loads(args.hold.read_text()) if args.hold else {}

    settings = get_settings()
    key = settings.odoo_api_key.get_secret_value()
    if not settings.odoo_url or not key:
        print("Set ODOO_URL and ODOO_API_KEY (and ODOO_DATABASE) in .env first.", file=sys.stderr)
        return 2
    target = f"{urlparse(settings.odoo_url).hostname} / {settings.odoo_database or 'default db'}"
    print(f"Odoo: {target}")

    async with OdooClient(settings.odoo_url, key, settings.odoo_database or None) as odoo:
        plan = await plan_upload(
            odoo, products, parts, vendor_name=args.vendor, currency=args.currency, hold=hold
        )
        print(plan.report())
        if not args.apply:
            print("\nDry run: nothing was written. Add --apply to write the create steps.")
            return 0
        run_id = f"upload-{uuid.uuid4().hex[:8]}"
        done = await apply_plan(odoo, plan, run_id=run_id)
        print(f"\nRun {run_id}:")
        for step in done:
            print(step.line())
    return 0


if __name__ == "__main__":
    raise SystemExit(asyncio.run(main(sys.argv[1:])))
