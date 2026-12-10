"""Typed Pydantic schemas shared by tools, autonomous agents, and Make workflows."""

from __future__ import annotations

from typing import Any

from pydantic import BaseModel, Field


class NewsArticle(BaseModel):
    """Normalized RSS/Atom news article item."""

    title: str
    source: str
    region: str
    url: str = ""
    published: str = ""
    summary: str = ""


class MarketQuote(BaseModel):
    """Normalized equity, index, FX, or commodity quote."""

    symbol: str
    name: str
    region: str
    category: str
    currency: str
    price: float
    prev_close: float
    change: float
    change_pct: float
    market_time: str = ""


class MetalsSpreadReport(BaseModel):
    """Calculated Gold & Silver prices, USD spread, ratio, and INR parity comparison."""

    timestamp: str
    gold_usd_oz: float
    gold_prev_usd_oz: float
    gold_change_pct: float
    silver_usd_oz: float
    silver_prev_usd_oz: float
    silver_change_pct: float
    usd_inr: float
    gold_silver_ratio: float
    prev_gold_silver_ratio: float
    gsr_change: float
    usd_oz_spread: float
    performance_divergence_pct: float
    gold_inr_per_10g_parity: float
    silver_inr_per_10g_parity: float
    silver_inr_per_1kg_parity: float
    gold_vs_silver_10g_inr_diff: float
    parity_note: str


class AgentFinding(BaseModel):
    """Structured output returned by each specialist autonomous agent."""

    agent_name: str
    domain: str
    execution_mode: str
    headline: str
    key_takeaways: list[str] = Field(default_factory=list)
    risks_and_signals: list[str] = Field(default_factory=list)
    narrative_summary: str
    metrics: dict[str, Any] = Field(default_factory=dict)
    top_stories: list[NewsArticle] = Field(default_factory=list)
    tools_used: list[str] = Field(default_factory=list)


class ExecutiveDigest(BaseModel):
    """Final synthesized intelligence digest across all 4 specialist agents."""

    generated_at: str
    execution_mode: str
    groq_model: str
    overall_headline: str
    executive_summary: str
    cross_market_correlations: list[str] = Field(default_factory=list)
    actionable_watchlist: list[str] = Field(default_factory=list)
    stocks: AgentFinding
    mncs: AgentFinding
    metals: AgentFinding
    geopolitics: AgentFinding
