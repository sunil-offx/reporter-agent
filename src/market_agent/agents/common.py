"""Shared tool factories and formatting helpers for specialist agents."""

from __future__ import annotations

import json
from typing import Any, Sequence

from market_agent.config import FeedSource, Settings, TickerSpec
from market_agent.llm import AgentTool
from market_agent.models import MarketQuote, NewsArticle
from market_agent.tools.market_quotes import fetch_quotes
from market_agent.tools.rss_fetcher import fetch_feeds


def compact_articles_payload(articles: list[NewsArticle], limit: int = 12) -> str:
    """Serialize top articles concisely to keep LLM tool outputs compact."""
    items = [
        {
            "title": a.title,
            "source": a.source,
            "region": a.region,
            "published": a.published,
            "summary": a.summary[:180],
        }
        for a in articles[:limit]
    ]
    return json.dumps({"count": len(articles), "articles": items}, ensure_ascii=False)


def compact_quotes_payload(quotes: list[MarketQuote]) -> str:
    """Serialize live quotes concisely for LLM tool responses."""
    items = [
        {
            "symbol": q.symbol,
            "name": q.name,
            "region": q.region,
            "currency": q.currency,
            "price": q.price,
            "prev_close": q.prev_close,
            "change_pct": q.change_pct,
        }
        for q in quotes
    ]
    return json.dumps({"count": len(quotes), "quotes": items}, ensure_ascii=False)


def make_news_tool(
    tool_name: str,
    description: str,
    feeds: Sequence[FeedSource],
    settings: Settings,
    state: dict[str, Any],
) -> AgentTool:
    """Create a callable RSS news collector tool bound to agent state."""

    async def _handler(args: dict[str, Any]) -> str:
        limit = int(args.get("max_articles", 12))
        articles = await fetch_feeds(
            feeds,
            max_per_feed=settings.max_articles_per_feed,
            timeout_seconds=settings.request_timeout_seconds,
        )
        state["articles"] = articles
        return compact_articles_payload(articles, limit=max(4, min(limit, 16)))

    return AgentTool(
        name=tool_name,
        description=description,
        parameters={
            "type": "object",
            "properties": {
                "max_articles": {
                    "type": "integer",
                    "description": "Maximum number of articles to inspect (4-16).",
                }
            },
        },
        handler=_handler,
    )


def make_quotes_tool(
    tool_name: str,
    description: str,
    tickers: Sequence[TickerSpec],
    settings: Settings,
    state: dict[str, Any],
) -> AgentTool:
    """Create a callable market quote fetcher tool bound to agent state."""

    async def _handler(_args: dict[str, Any]) -> str:
        quotes = await fetch_quotes(
            tickers, timeout_seconds=settings.request_timeout_seconds
        )
        state["quotes"] = quotes
        return compact_quotes_payload(quotes)

    return AgentTool(
        name=tool_name,
        description=description,
        parameters={"type": "object", "properties": {}},
        handler=_handler,
    )


def format_quote_line(q: MarketQuote) -> str:
    sign = "+" if q.change_pct >= 0 else ""
    return f"{q.name} ({q.symbol}): {q.price:,.2f} {q.currency} ({sign}{q.change_pct:.2f}%)"
