"""Unit tests for Gold & Silver price difference, GSR, and INR parity math."""

import pytest

from market_agent.models import MarketQuote
from market_agent.tools.metals_pricing import TROY_OUNCE_IN_GRAMS, build_metals_spread_from_quotes


def test_metals_spread_calculation() -> None:
    gold = MarketQuote(
        symbol="GC=F",
        name="Gold Futures",
        region="Global",
        category="metal",
        currency="USD",
        price=3800.0,
        prev_close=3760.0,
        change=40.0,
        change_pct=1.06,
    )
    silver = MarketQuote(
        symbol="SI=F",
        name="Silver Futures",
        region="Global",
        category="metal",
        currency="USD",
        price=45.0,
        prev_close=45.0,
        change=0.0,
        change_pct=0.0,
    )
    usdinr = MarketQuote(
        symbol="USDINR=X",
        name="USD/INR",
        region="FX",
        category="fx",
        currency="INR",
        price=90.0,
        prev_close=90.0,
        change=0.0,
        change_pct=0.0,
    )

    report = build_metals_spread_from_quotes(gold, silver, usdinr)

    assert report.usd_oz_spread == 3755.0
    assert report.gold_silver_ratio == round(3800.0 / 45.0, 2)
    assert report.prev_gold_silver_ratio == round(3760.0 / 45.0, 2)
    assert report.gsr_change > 0
    assert report.performance_divergence_pct == 1.06

    expected_gold_10g = round((3800.0 / TROY_OUNCE_IN_GRAMS) * 10.0 * 90.0, 2)
    expected_silver_10g = round((45.0 / TROY_OUNCE_IN_GRAMS) * 10.0 * 90.0, 2)
    assert report.gold_inr_per_10g_parity == expected_gold_10g
    assert report.silver_inr_per_10g_parity == expected_silver_10g
    assert report.gold_vs_silver_10g_inr_diff == round(expected_gold_10g - expected_silver_10g, 2)


def test_metals_spread_rejects_zero_silver() -> None:
    gold = MarketQuote(
        symbol="GC=F", name="Gold", region="Global", category="metal", currency="USD",
        price=3800.0, prev_close=3800.0, change=0.0, change_pct=0.0,
    )
    silver = MarketQuote(
        symbol="SI=F", name="Silver", region="Global", category="metal", currency="USD",
        price=0.0, prev_close=45.0, change=0.0, change_pct=0.0,
    )
    usdinr = MarketQuote(
        symbol="USDINR=X", name="USD/INR", region="FX", category="fx", currency="INR",
        price=90.0, prev_close=90.0, change=0.0, change_pct=0.0,
    )
    with pytest.raises(ValueError):
        build_metals_spread_from_quotes(gold, silver, usdinr)
