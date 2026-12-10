"""Big Indian & Global MNC Corporate Intelligence Agent."""

from __future__ import annotations

import asyncio
from typing import Any

from market_agent.agents.base import BaseSpecialistAgent
from market_agent.agents.common import format_quote_line, make_news_tool, make_quotes_tool
from market_agent.config import GLOBAL_MNC_TICKERS, INDIA_MNC_TICKERS, MNC_FEEDS
from market_agent.llm import AgentTool
from market_agent.models import AgentFinding, MarketQuote, NewsArticle
from market_agent.tools.market_quotes import fetch_quotes
from market_agent.tools.rss_fetcher import fetch_feeds

ALL_MNC_TICKERS = INDIA_MNC_TICKERS + GLOBAL_MNC_TICKERS


class MNCAgent(BaseSpecialistAgent):
    name = "MNCAgent"
    domain = "Big MNCs (India & Global Companies)"

    def system_prompt(self) -> str:
        return (
            "You are an autonomous Corporate & MNC Intelligence Agent tracking major Indian MNCs "
            "(Reliance, TCS, Infosys, HDFC Bank, ICICI Bank, Bharti Airtel, L&T, Tata Motors PV, Wipro) "
            "and Global MNCs (Apple, Microsoft, NVIDIA, Amazon, Alphabet, Meta). "
            "Call BOTH `fetch_mnc_quotes` and `fetch_mnc_news`. "
            "Highlight earnings, M&A/deals, AI/capex, regulatory news, and top stock movers across India & Global giants. "
            "Respond ONLY with JSON: "
            '{"headline": string, "key_takeaways": [string], "risks_and_signals": [string], "narrative_summary": string}.'
        )

    def build_tools(self, state: dict[str, Any]) -> list[AgentTool]:
        return [
            make_quotes_tool(
                "fetch_mnc_quotes",
                "Fetch live prices and daily % changes for major Indian and Global MNC stocks.",
                ALL_MNC_TICKERS,
                self.settings,
                state,
            ),
            make_news_tool(
                "fetch_mnc_news",
                "Fetch live corporate, earnings, M&A, and enterprise news for Indian and Global MNCs.",
                MNC_FEEDS,
                self.settings,
                state,
            ),
        ]

    async def precollect_grounded_data(self, state: dict[str, Any]) -> list[str]:
        quotes, articles = await asyncio.gather(
            fetch_quotes(ALL_MNC_TICKERS, timeout_seconds=self.settings.request_timeout_seconds),
            fetch_feeds(
                MNC_FEEDS,
                max_per_feed=self.settings.max_articles_per_feed,
                timeout_seconds=self.settings.request_timeout_seconds,
            ),
        )
        state["quotes"] = quotes
        state["articles"] = articles
        return ["fetch_mnc_quotes", "fetch_mnc_news"]

    def synthesize_fallback(self, state: dict[str, Any], tools_used: list[str], reason: str) -> AgentFinding:
        quotes: list[MarketQuote] = state.get("quotes", [])
        articles: list[NewsArticle] = state.get("articles", [])

        india = sorted([q for q in quotes if "India" in q.region], key=lambda q: q.change_pct, reverse=True)
        global_mnc = sorted([q for q in quotes if "Global" in q.region], key=lambda q: q.change_pct, reverse=True)

        takeaways: list[str] = []
        if india:
            takeaways.append(f"India MNC leader: {format_quote_line(india[0])}")
            if len(india) > 1:
                takeaways.append(f"India MNC laggard: {format_quote_line(india[-1])}")
        if global_mnc:
            takeaways.append(f"Global MNC leader: {format_quote_line(global_mnc[0])}")
            if len(global_mnc) > 1:
                takeaways.append(f"Global MNC laggard: {format_quote_line(global_mnc[-1])}")
        for art in articles[:3]:
            takeaways.append(f"[{art.source}] {art.title}")

        risks: list[str] = []
        decliners = [q for q in quotes if q.change_pct <= -1.5]
        if decliners:
            risks.append(
                "Notable MNC pullbacks (>=1.5% down): "
                + ", ".join(f"{q.name} ({q.change_pct:+.2f}%)" for q in decliners[:4])
            )
        advancers = [q for q in quotes if q.change_pct >= 1.5]
        if advancers:
            risks.append(
                "Momentum MNC gainers (>=1.5% up): "
                + ", ".join(f"{q.name} ({q.change_pct:+.2f}%)" for q in advancers[:4])
            )

        headline = "Indian & Global MNC Movers and Corporate News"
        if india and global_mnc:
            headline = (
                f"MNC Pulse: {india[0].name} ({india[0].change_pct:+.2f}%) & "
                f"{global_mnc[0].name} ({global_mnc[0].change_pct:+.2f}%) Lead Cohort"
            )

        narrative_parts = []
        if india:
            narrative_parts.append("India MNCs tracked: " + "; ".join(format_quote_line(q) for q in india) + ".")
        if global_mnc:
            narrative_parts.append("Global MNCs tracked: " + "; ".join(format_quote_line(q) for q in global_mnc) + ".")
        if articles:
            narrative_parts.append(
                "Top corporate developments: " + " | ".join(f"{a.title} [{a.source}]" for a in articles[:5]) + "."
            )

        return AgentFinding(
            agent_name=self.name,
            domain=self.domain,
            execution_mode=reason,
            headline=headline,
            key_takeaways=takeaways[:7],
            risks_and_signals=risks,
            narrative_summary=" ".join(narrative_parts),
            metrics={
                "india_mncs": [q.model_dump() for q in india],
                "global_mncs": [q.model_dump() for q in global_mnc],
                "article_count": len(articles),
            },
            top_stories=articles[:8],
            tools_used=tools_used,
        )
