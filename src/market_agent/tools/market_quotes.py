"""Live equity, index, FX, and commodity quote fetcher via Yahoo Finance v8 JSON."""

from __future__ import annotations

import asyncio
from datetime import datetime, timezone
from typing import Iterable
from urllib.parse import quote

import httpx

from market_agent.config import TickerSpec
from market_agent.models import MarketQuote

_HEADERS = {
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36",
    "Accept": "application/json",
}


def _extract_prev_close(meta: dict, closes: list[float]) -> float:
    """Pick the prior session close reliably without using 5d-ago chartPreviousClose."""
    if len(closes) >= 2:
        return float(closes[-2])
    prev = meta.get("previousClose") or meta.get("chartPreviousClose")
    if prev is not None:
        return float(prev)
    return float(meta.get("regularMarketPrice", 0.0))


async def fetch_single_quote(
    client: httpx.AsyncClient, spec: TickerSpec, range_window: str = "5d"
) -> MarketQuote | None:
    """Fetch a single quote from Yahoo Finance chart API."""
    encoded = quote(spec.symbol, safe="")
    url = f"https://query1.finance.yahoo.com/v8/finance/chart/{encoded}?interval=1d&range={range_window}"
    try:
        resp = await client.get(url, headers=_HEADERS)
        resp.raise_for_status()
        payload = resp.json()
        result = payload["chart"]["result"][0]
        meta = result["meta"]
        raw_closes = result.get("indicators", {}).get("quote", [{}])[0].get("close", [])
        closes = [float(c) for c in raw_closes if c is not None]

        price = float(meta.get("regularMarketPrice") or (closes[-1] if closes else 0.0))
        prev_close = _extract_prev_close(meta, closes)
        change = price - prev_close
        change_pct = (change / prev_close * 100.0) if prev_close else 0.0

        ts = meta.get("regularMarketTime")
        market_time = (
            datetime.fromtimestamp(ts, tz=timezone.utc).strftime("%Y-%m-%d %H:%M UTC")
            if ts
            else ""
        )

        return MarketQuote(
            symbol=spec.symbol,
            name=spec.name,
            region=spec.region,
            category=spec.category,
            currency=str(meta.get("currency", "USD")),
            price=round(price, 4),
            prev_close=round(prev_close, 4),
            change=round(change, 4),
            change_pct=round(change_pct, 2),
            market_time=market_time,
        )
    except Exception:
        return None


async def fetch_quotes(
    specs: Iterable[TickerSpec],
    timeout_seconds: float = 12.0,
) -> list[MarketQuote]:
    """Concurrently fetch live market quotes for a collection of instruments."""
    spec_list = list(specs)
    if not spec_list:
        return []
    async with httpx.AsyncClient(timeout=timeout_seconds) as client:
        results = await asyncio.gather(*(fetch_single_quote(client, s) for s in spec_list))
    return [q for q in results if q is not None]
