"""Stocks & Global/Indian Equity Indices Specialist Agent."""

from __future__ import annotations

import asyncio
from typing import Any

from market_agent.agents.base import BaseSpecialistAgent
from market_agent.agents.common import format_quote_line, make_news_tool, make_quotes_tool
from market_agent.config import INDEX_TICKERS, STOCKS_FEEDS
from market_agent.llm import AgentTool
from market_agent.models import AgentFinding, MarketQuote, NewsArticle
from market_agent.tools.market_quotes import fetch_quotes
from market_agent.tools.rss_fetcher import fetch_feeds


class StocksAgent(BaseSpecialistAgent):
    name = "StocksAgent"
    domain = "Stocks & Global/Indian Equity Markets"

    def system_prompt(self) -> str:
        return (
            "You are an autonomous Equities & Index Market Intelligence Agent covering India (NIFTY 50, SENSEX) "
            "and Global markets (S&P 500, NASDAQ, Dow Jones, FTSE 100, Nikkei 225). "
            "Call BOTH `fetch_index_quotes` and `fetch_stocks_news` before summarizing. "
            "Respond ONLY with JSON matching this schema: "
            '{"headline": string, "key_takeaways": [string], "risks_and_signals": [string], "narrative_summary": string}. '
            "Cite exact index levels and percentage changes from your tool output."
        )

    def build_tools(self, state: dict[str, Any]) -> list[AgentTool]:
        return [
            make_quotes_tool(
                "fetch_index_quotes",
                "Fetch live prices and daily % changes for NIFTY 50, SENSEX, S&P 500, NASDAQ, Dow, FTSE 100, and Nikkei 225.",
                INDEX_TICKERS,
                self.settings,
                state,
            ),
            make_news_tool(
                "fetch_stocks_news",
                "Fetch live Indian and global stock market news headlines from Economic Times, LiveMint, Moneycontrol, and CNBC.",
                STOCKS_FEEDS,
                self.settings,
                state,
            ),
        ]

    async def precollect_grounded_data(self, state: dict[str, Any]) -> list[str]:
        quotes, articles = await asyncio.gather(
            fetch_quotes(INDEX_TICKERS, timeout_seconds=self.settings.request_timeout_seconds),
            fetch_feeds(
                STOCKS_FEEDS,
                max_per_feed=self.settings.max_articles_per_feed,
                timeout_seconds=self.settings.request_timeout_seconds,
            ),
        )
        state["quotes"] = quotes
        state["articles"] = articles
        return ["fetch_index_quotes", "fetch_stocks_news"]

    def synthesize_fallback(self, state: dict[str, Any], tools_used: list[str], reason: str) -> AgentFinding:
        quotes: list[MarketQuote] = state.get("quotes", [])
        articles: list[NewsArticle] = state.get("articles", [])

        india = [q for q in quotes if q.region == "India"]
        global_idx = [q for q in quotes if q.region != "India"]
        gainers = sorted(quotes, key=lambda q: q.change_pct, reverse=True)
        top_gainer = gainers[0] if gainers else None
        top_loser = gainers[-1] if gainers else None

        takeaways = [format_quote_line(q) for q in quotes]
        if articles:
            takeaways.append(f"Lead market story ({articles[0].source}): {articles[0].title}")

        risks: list[str] = []
        if top_loser and top_loser.change_pct < 0:
            risks.append(f"Index drag observed in {top_loser.name} ({top_loser.change_pct:+.2f}%).")
        if india and global_idx:
            india_avg = sum(q.change_pct for q in india) / len(india)
            glob_avg = sum(q.change_pct for q in global_idx) / len(global_idx)
            risks.append(
                f"Regional divergence: India benchmark avg {india_avg:+.2f}% vs Global benchmark avg {glob_avg:+.2f}%."
            )

        headline = "India & Global Equities Mixed"
        if top_gainer and top_loser:
            headline = (
                f"Equities Snapshot: {top_gainer.name} leads ({top_gainer.change_pct:+.2f}%) "
                f"while {top_loser.name} at {top_loser.change_pct:+.2f}%"
            )

        narrative_parts = []
        if india:
            narrative_parts.append("Indian benchmarks: " + "; ".join(format_quote_line(q) for q in india) + ".")
        if global_idx:
            narrative_parts.append("Global benchmarks: " + "; ".join(format_quote_line(q) for q in global_idx) + ".")
        if articles:
            narrative_parts.append(
                "Key equity headlines include: "
                + " | ".join(f"{a.title} [{a.source}]" for a in articles[:4])
                + "."
            )

        return AgentFinding(
            agent_name=self.name,
            domain=self.domain,
            execution_mode=reason,
            headline=headline,
            key_takeaways=takeaways[:7],
            risks_and_signals=risks,
            narrative_summary=" ".join(narrative_parts),
            metrics={"quotes": [q.model_dump() for q in quotes], "article_count": len(articles)},
            top_stories=articles[:8],
            tools_used=tools_used,
        )
