"""Daily exchange rates to US dollars, for documents in another currency.

The rates are the daily reference (mid-market) rates published by the free
currency-api (github.com/fawazahmed0/exchange-api), served from two mirrors.
It covers CNY and VND, which the ECB's rates do not. Only a date and a
currency code are sent.
"""

from __future__ import annotations

import datetime as dt
from dataclasses import dataclass

import httpx

MIRRORS = (
    "https://cdn.jsdelivr.net/npm/@fawazahmed0/currency-api@{day}/v1/currencies/usd.min.json",
    "https://{day}.currency-api.pages.dev/v1/currencies/usd.min.json",
)
SOURCE = "daily reference rate (currency-api)"


class RateError(Exception):
    pass


@dataclass(frozen=True)
class Rate:
    currency: str  # ISO code, upper case
    day: str  # the date the rate is for, YYYY-MM-DD
    per_usd: float  # units of the currency one US dollar buys

    def to_usd(self, amount: float) -> float:
        return amount / self.per_usd

    def text(self) -> str:
        return f"1 USD = {self.per_usd:,.4f} {self.currency} on {self.day}"


class ExchangeRates:
    def __init__(self, http: httpx.AsyncClient | None = None) -> None:
        self._http = http or httpx.AsyncClient(timeout=15)
        self._tables: dict[str, tuple[str, dict[str, float]]] = {}

    async def _table(self, day: str) -> tuple[str, dict[str, float]]:
        if day not in self._tables:
            errors = []
            for mirror in MIRRORS:
                try:
                    response = await self._http.get(mirror.format(day=day))
                    response.raise_for_status()
                    body = response.json()
                    self._tables[day] = (body["date"], body["usd"])
                    break
                except (httpx.HTTPError, ValueError, KeyError) as error:
                    errors.append(f"{type(error).__name__}")
            else:
                raise RateError(f"no rates for {day} ({', '.join(errors)})")
        return self._tables[day]

    async def per_usd(self, currency: str, day: dt.date | None) -> Rate:
        """The rate on ``day``; the latest one for no date or a date not published yet."""
        today = dt.date.today()
        wanted = "latest" if day is None or day >= today else day.isoformat()
        published, table = await self._table(wanted)
        code = currency.strip().lower()
        if code not in table:
            raise RateError(f"no rate for {currency.upper()}")
        return Rate(currency.upper(), published, float(table[code]))


def parse_day(text: str | None) -> dt.date | None:
    try:
        return dt.date.fromisoformat((text or "").strip()[:10])
    except ValueError:
        return None
