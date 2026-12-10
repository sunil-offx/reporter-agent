"""Gold & Silver Price Difference, Gold-Silver Ratio, and Bullion Parity Agent."""

from __future__ import annotations

import asyncio
import json
from typing import Any

from market_agent.agents.base import BaseSpecialistAgent
from market_agent.agents.common import make_news_tool
from market_agent.config import METALS_FEEDS
from market_agent.llm import AgentTool
from market_agent.models import AgentFinding, MetalsSpreadReport, NewsArticle
from market_agent.tools.metals_pricing import compute_metals_spread
from market_agent.tools.rss_fetcher import fetch_feeds


class MetalsAgent(BaseSpecialistAgent):
    name = "MetalsAgent"
    domain = "Gold & Silver Price Difference and Bullion Spread"

    def system_prompt(self) -> str:
        return (
            "You are an autonomous Precious Metals & Bullion Spread Agent specializing in Gold vs Silver price difference, "
            "the Gold-Silver Ratio (GSR), performance divergence, and USD/INR parity in India. "
            "Call BOTH `compute_gold_silver_spread` and `fetch_metals_news`. "
            "Clearly explain both the USD/oz spread, GSR shift, and INR/10g vs INR/1kg parity difference. "
            "Respond ONLY with JSON: "
            '{"headline": string, "key_takeaways": [string], "risks_and_signals": [string], "narrative_summary": string}.'
        )

    def build_tools(self, state: dict[str, Any]) -> list[AgentTool]:
        async def _spread_handler(_args: dict[str, Any]) -> str:
            spread = await compute_metals_spread(
                timeout_seconds=self.settings.request_timeout_seconds
            )
            if spread is None:
                return json.dumps({"error": "Failed to fetch live Gold/Silver/USDINR quotes."})
            state["extra"]["spread"] = spread
            state["extra"]["metrics"] = spread.model_dump()
            return spread.model_dump_json()

        return [
            AgentTool(
                name="compute_gold_silver_spread",
                description="Fetch live Gold (GC=F), Silver (SI=F), and USD/INR (USDINR=X) and compute exact price difference, Gold-Silver Ratio, and INR parity.",
                parameters={"type": "object", "properties": {}},
                handler=_spread_handler,
            ),
            make_news_tool(
                "fetch_metals_news",
                "Fetch live news affecting Gold & Silver prices in COMEX and India (MCX).",
                METALS_FEEDS,
                self.settings,
                state,
            ),
        ]

    async def precollect_grounded_data(self, state: dict[str, Any]) -> list[str]:
        spread, articles = await asyncio.gather(
            compute_metals_spread(timeout_seconds=self.settings.request_timeout_seconds),
            fetch_feeds(
                METALS_FEEDS,
                max_per_feed=self.settings.max_articles_per_feed,
                timeout_seconds=self.settings.request_timeout_seconds,
            ),
        )
        if spread is not None:
            state["extra"]["spread"] = spread
            state["extra"]["metrics"] = spread.model_dump()
        state["articles"] = articles
        return ["compute_gold_silver_spread", "fetch_metals_news"]

    def synthesize_fallback(self, state: dict[str, Any], tools_used: list[str], reason: str) -> AgentFinding:
        spread: MetalsSpreadReport | None = state.get("extra", {}).get("spread")
        articles: list[NewsArticle] = state.get("articles", [])

        if spread is None:
            return AgentFinding(
                agent_name=self.name,
                domain=self.domain,
                execution_mode=reason,
                headline="Gold & Silver Live Data Unavailable",
                key_takeaways=["Unable to compute live spread because bullion feed failed."],
                risks_and_signals=["Verify network connectivity to Yahoo Finance endpoints."],
                narrative_summary="Live Gold/Silver quote retrieval failed during this run.",
                metrics={},
                top_stories=articles[:6],
                tools_used=tools_used,
            )

        outperformer = "Gold" if spread.performance_divergence_pct >= 0 else "Silver"
        gsr_trend = "widened" if spread.gsr_change >= 0 else "compressed"

        takeaways = [
            f"Gold (GC=F): ${spread.gold_usd_oz:,.2f}/oz ({spread.gold_change_pct:+.2f}%) | INR base parity: Rs {spread.gold_inr_per_10g_parity:,.2f} per 10g",
            f"Silver (SI=F): ${spread.silver_usd_oz:,.3f}/oz ({spread.silver_change_pct:+.2f}%) | INR base parity: Rs {spread.silver_inr_per_1kg_parity:,.2f} per 1kg (Rs {spread.silver_inr_per_10g_parity:,.2f} per 10g)",
            f"Gold - Silver Price Difference: ${spread.usd_oz_spread:,.2f}/oz | Equal-weight 10g INR diff: Rs {spread.gold_vs_silver_10g_inr_diff:,.2f}",
            f"Gold-Silver Ratio (GSR): {spread.gold_silver_ratio:.2f}x (prev {spread.prev_gold_silver_ratio:.2f}x, {gsr_trend} by {spread.gsr_change:+.2f})",
            f"Relative Performance Divergence: {outperformer} outperformed by {abs(spread.performance_divergence_pct):.2f} percentage points (USD/INR: {spread.usd_inr:.2f})",
        ]

        risks = [
            f"GSR at {spread.gold_silver_ratio:.2f}x indicates Gold costs {spread.gold_silver_ratio:.2f}x Silver per troy ounce.",
            spread.parity_note,
        ]
        if abs(spread.performance_divergence_pct) >= 0.8:
            risks.append(
                f"Noticeable divergence ({spread.performance_divergence_pct:+.2f} pp) suggests asymmetric safe-haven vs industrial demand flows."
            )

        headline = (
            f"Gold ${spread.gold_usd_oz:,.2f} vs Silver ${spread.silver_usd_oz:,.2f}/oz — "
            f"Spread ${spread.usd_oz_spread:,.2f}, Ratio {spread.gold_silver_ratio:.2f}x"
        )
        narrative = (
            f"COMEX Gold trades at ${spread.gold_usd_oz:,.2f}/oz ({spread.gold_change_pct:+.2f}%) while Silver stands at "
            f"${spread.silver_usd_oz:,.3f}/oz ({spread.silver_change_pct:+.2f}%), creating an absolute USD/oz spread of "
            f"${spread.usd_oz_spread:,.2f}/oz and a Gold-Silver Ratio of {spread.gold_silver_ratio:.2f}x ({gsr_trend} from "
            f"{spread.prev_gold_silver_ratio:.2f}x). At live USD/INR {spread.usd_inr:.2f}, international base parity equals "
            f"Rs {spread.gold_inr_per_10g_parity:,.2f} per 10g for Gold vs Rs {spread.silver_inr_per_10g_parity:,.2f} per 10g "
            f"(Rs {spread.silver_inr_per_1kg_parity:,.2f} per 1kg) for Silver — an equal-weight 10g price difference of "
            f"Rs {spread.gold_vs_silver_10g_inr_diff:,.2f} before Indian duties and GST."
        )

        return AgentFinding(
            agent_name=self.name,
            domain=self.domain,
            execution_mode=reason,
            headline=headline,
            key_takeaways=takeaways,
            risks_and_signals=risks,
            narrative_summary=narrative,
            metrics=spread.model_dump(),
            top_stories=articles[:8],
            tools_used=tools_used,
        )
