"""War, Geopolitics, Energy Shock, and World Market Impact Agent."""

from __future__ import annotations

import asyncio
from typing import Any

from market_agent.agents.base import BaseSpecialistAgent
from market_agent.agents.common import format_quote_line, make_news_tool, make_quotes_tool
from market_agent.config import GEOPOLITICS_FEEDS, MACRO_COMMODITY_TICKERS
from market_agent.llm import AgentTool
from market_agent.models import AgentFinding, MarketQuote, NewsArticle
from market_agent.tools.market_quotes import fetch_quotes
from market_agent.tools.rss_fetcher import fetch_feeds


class GeopoliticsAgent(BaseSpecialistAgent):
    name = "GeopoliticsAgent"
    domain = "War & World Market Affecting News"

    def system_prompt(self) -> str:
        return (
            "You are an autonomous Geopolitical Risk, War & World Macro Market Impact Agent. "
            "Call BOTH `fetch_macro_commodity_quotes` (Brent Crude, WTI Crude, USD/INR) and `fetch_geopolitics_news`. "
            "Analyze active wars/conflicts, sanctions, trade/tariff moves, shipping chokepoints, and crude oil reactions, "
            "explicitly linking them to global stock risk sentiment, inflation, India import costs, and Gold/Silver safe-haven flows. "
            "Respond ONLY with JSON: "
            '{"headline": string, "key_takeaways": [string], "risks_and_signals": [string], "narrative_summary": string}.'
        )

    def build_tools(self, state: dict[str, Any]) -> list[AgentTool]:
        return [
            make_quotes_tool(
                "fetch_macro_commodity_quotes",
                "Fetch live Brent Crude (BZ=F), WTI Crude (CL=F), and USD/INR (USDINR=X) macro shock indicators.",
                MACRO_COMMODITY_TICKERS,
                self.settings,
                state,
            ),
            make_news_tool(
                "fetch_geopolitics_news",
                "Fetch live war, conflict, sanctions, shipping, and global macro-impact news from BBC, CNBC World, Al Jazeera, and Google News.",
                GEOPOLITICS_FEEDS,
                self.settings,
                state,
            ),
        ]

    async def precollect_grounded_data(self, state: dict[str, Any]) -> list[str]:
        quotes, articles = await asyncio.gather(
            fetch_quotes(MACRO_COMMODITY_TICKERS, timeout_seconds=self.settings.request_timeout_seconds),
            fetch_feeds(
                GEOPOLITICS_FEEDS,
                max_per_feed=self.settings.max_articles_per_feed,
                timeout_seconds=self.settings.request_timeout_seconds,
            ),
        )
        state["quotes"] = quotes
        state["articles"] = articles
        return ["fetch_macro_commodity_quotes", "fetch_geopolitics_news"]

    def synthesize_fallback(self, state: dict[str, Any], tools_used: list[str], reason: str) -> AgentFinding:
        quotes: list[MarketQuote] = state.get("quotes", [])
        articles: list[NewsArticle] = state.get("articles", [])

        conflict_keywords = (
            "war", "strike", "missile", "sanction", "tariff", "ceasefire",
            "military", "oil", "iran", "ukraine", "russia", "gaza", "israel",
            "china", "taiwan", "red sea", "strait", "nato", "nuclear",
        )
        market_relevant = [
            a for a in articles
            if any(k in (a.title + " " + a.summary).lower() for k in conflict_keywords)
        ] or articles

        takeaways = [format_quote_line(q) for q in quotes]
        for art in market_relevant[:4]:
            takeaways.append(f"[{art.source}] {art.title}")

        brent = next((q for q in quotes if q.symbol == "BZ=F"), None)
        risks: list[str] = []
        if brent:
            direction = "upside inflation/import pressure" if brent.change_pct >= 0 else "easing energy pressure"
            risks.append(f"Brent Crude at ${brent.price:.2f}/bbl ({brent.change_pct:+.2f}%) signals {direction} for oil-importing markets like India.")
        if market_relevant:
            risks.append(f"Tracked {len(market_relevant)} conflict/macro-sensitive headlines across global news wires.")

        headline = "Geopolitical & Energy Transmission Check"
        if brent:
            headline = f"War & World Market Risk: Brent Crude at ${brent.price:.2f}/bbl ({brent.change_pct:+.2f}%)"

        narrative = "Macro transmission indicators: " + (
            "; ".join(format_quote_line(q) for q in quotes) if quotes else "No live macro quotes."
        )
        if market_relevant:
            narrative += " Top geopolitical stories: " + " | ".join(
                f"{a.title} [{a.source}]" for a in market_relevant[:5]
            ) + "."

        return AgentFinding(
            agent_name=self.name,
            domain=self.domain,
            execution_mode=reason,
            headline=headline,
            key_takeaways=takeaways[:7],
            risks_and_signals=risks,
            narrative_summary=narrative,
            metrics={"macro_quotes": [q.model_dump() for q in quotes], "article_count": len(articles)},
            top_stories=market_relevant[:8],
            tools_used=tools_used,
        )
