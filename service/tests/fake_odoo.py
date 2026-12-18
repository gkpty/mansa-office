"""An in-memory Odoo with just enough of search_read, create and message_post for tests."""

from __future__ import annotations

from collections import defaultdict
from typing import Any


def _value(record: dict[str, Any], path: str, db: FakeOdoo) -> Any:
    """Field value, following one dotted many2one hop such as product_id.product_tmpl_id."""
    head, _, rest = path.partition(".")
    value = record.get(head)
    if isinstance(value, list):
        value = value[0]
    if rest and value is not None:
        model = {"product_id": "product.product"}[head]
        target = next(r for r in db.records[model] if r["id"] == value)
        return _value(target, rest, db)
    return value


class FakeOdoo:
    def __init__(self) -> None:
        self.records: dict[str, list[dict[str, Any]]] = defaultdict(list)
        self.models = {"mrp.bom"}
        self.creates: list[tuple[str, dict[str, Any]]] = []
        self.writes: list[tuple[str, list[int], dict[str, Any]]] = []
        self.notes: list[tuple[str, int, str]] = []
        self._next = 100

    def add(self, model: str, **values: Any) -> int:
        self._next += 1
        self.records[model].append({"id": self._next, **values})
        return self._next

    def _matches(self, record: dict[str, Any], domain: list[Any]) -> bool:
        for field, op, expected in domain:
            value = _value(record, field, self)
            if value is None and expected is False:
                value = False  # Odoo reads an empty field as False
            if op == "=" and value != expected:
                return False
            if op == "=ilike" and str(value or "").lower() != str(expected).lower():
                return False
            if op == "ilike" and str(expected).lower() not in str(value or "").lower():
                return False
            if op == "!=" and value == expected:
                return False
            if op == "in" and value not in expected:
                return False
            if op == ">" and not (value or 0) > expected:
                return False
        return True

    async def search_read(
        self,
        model: str,
        domain: list[Any],
        fields: list[str],
        *,
        limit: int | None = None,
        order: str | None = None,
    ) -> list[dict[str, Any]]:
        found = [dict(r) for r in self.records[model] if self._matches(r, domain)]
        return found[:limit] if limit else found

    async def model_exists(self, model: str) -> bool:
        return model in self.models

    async def call(
        self,
        model: str,
        method: str,
        *,
        ids: list[int] | None = None,
        context: dict[str, Any] | None = None,
        **params: Any,
    ) -> Any:
        if method == "create":
            new_ids = []
            for values in params["vals_list"]:
                self.creates.append((model, values))
                new_id = self.add(model, **values)
                new_ids.append(new_id)
                if model == "product.template":
                    # Odoo makes the single variant along with the template.
                    self.add(
                        "product.product",
                        product_tmpl_id=new_id,
                        default_code=values.get("default_code"),
                        barcode=values.get("barcode") or None,
                    )
            return new_ids
        if method == "write":
            assert ids
            for record in self.records[model]:
                if record["id"] in ids:
                    for key, value in params["vals"].items():
                        if isinstance(value, list) and value and isinstance(value[0], list):
                            current = list(record.get(key) or [])
                            for command in value:  # only (4, id): link
                                assert command[0] == 4
                                if command[1] not in current:
                                    current.append(command[1])
                            record[key] = current
                        else:
                            record[key] = value
            self.writes.append((model, ids, params["vals"]))
            return True
        if method == "message_post":
            assert ids
            self.notes.append((model, ids[0], params["body"]))
            self._next += 1
            self.records["mail.message"].append(
                {"id": self._next, "model": model, "res_id": ids[0], "body": params["body"]}
            )
            return 1
        raise NotImplementedError(f"{model}.{method}")
