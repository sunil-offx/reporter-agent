"""Gold and Silver live pricing, Gold-Silver Ratio, USD spread, and INR parity analytics."""

from __future__ import annotations

from datetime import datetime, timezone

from market_agent.config import METALS_TICKERS
from market_agent.models import MarketQuote, MetalsSpreadReport
from market_agent.tools.market_quotes import fetch_quotes

TROY_OUNCE_IN_GRAMS = 31.1034768


def build_metals_spread_from_quotes(
    gold: MarketQuote, silver: MarketQuote, usdinr: MarketQuote
) -> MetalsSpreadReport:
    """Compute Gold vs Silver spread, ratio, divergence, and INR bullion parity from quotes."""
    if silver.price <= 0 or silver.prev_close <= 0:
        raise ValueError("Silver price must be positive to compute Gold-Silver Ratio.")
    if gold.price <= 0 or usdinr.price <= 0:
        raise ValueError("Gold price and USD/INR rate must be positive.")

    gsr = gold.price / silver.price
    prev_gsr = gold.prev_close / silver.prev_close
    gsr_change = gsr - prev_gsr
    usd_spread = gold.price - silver.price
    perf_div = gold.change_pct - silver.change_pct

    # International bullion base parity (before Indian customs duty, GST, and local MCX basis)
    gold_inr_10g = round((gold.price / TROY_OUNCE_IN_GRAMS) * 10.0 * usdinr.price, 2)
    silver_inr_10g = round((silver.price / TROY_OUNCE_IN_GRAMS) * 10.0 * usdinr.price, 2)
    silver_inr_1kg = round((silver.price / TROY_OUNCE_IN_GRAMS) * 1000.0 * usdinr.price, 2)
    diff_10g_inr = round(gold_inr_10g - silver_inr_10g, 2)

    return MetalsSpreadReport(
        timestamp=datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M UTC"),
        gold_usd_oz=round(gold.price, 2),
        gold_prev_usd_oz=round(gold.prev_close, 2),
        gold_change_pct=round(gold.change_pct, 2),
        silver_usd_oz=round(silver.price, 3),
        silver_prev_usd_oz=round(silver.prev_close, 3),
        silver_change_pct=round(silver.change_pct, 2),
        usd_inr=round(usdinr.price, 4),
        gold_silver_ratio=round(gsr, 2),
        prev_gold_silver_ratio=round(prev_gsr, 2),
        gsr_change=round(gsr_change, 2),
        usd_oz_spread=round(usd_spread, 2),
        performance_divergence_pct=round(perf_div, 2),
        gold_inr_per_10g_parity=round(gold_inr_10g, 2),
        silver_inr_per_10g_parity=round(silver_inr_10g, 2),
        silver_inr_per_1kg_parity=round(silver_inr_1kg, 2),
        gold_vs_silver_10g_inr_diff=round(diff_10g_inr, 2),
        parity_note=(
            "INR parity reflects COMEX spot/futures converted via live USD/INR "
            "(1 troy oz = 31.1034768 g) before Indian customs duty, GST (3%), and local MCX/retail premium."
        ),
    )


async def compute_metals_spread(timeout_seconds: float = 12.0) -> MetalsSpreadReport | None:
    """Fetch Gold (GC=F), Silver (SI=F), and USD/INR (USDINR=X) and compute price difference metrics."""
    quotes = await fetch_quotes(METALS_TICKERS, timeout_seconds=timeout_seconds)
    by_symbol = {q.symbol: q for q in quotes}
    gold = by_symbol.get("GC=F")
    silver = by_symbol.get("SI=F")
    usdinr = by_symbol.get("USDINR=X")
    if not (gold and silver and usdinr):
        return None
    return build_metals_spread_from_quotes(gold, silver, usdinr)
