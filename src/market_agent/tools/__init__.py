"""Tool implementations used by autonomous agents and the orchestrator."""

from market_agent.tools.market_quotes import fetch_quotes
from market_agent.tools.metals_pricing import compute_metals_spread
from market_agent.tools.rss_fetcher import fetch_feeds
from market_agent.tools.webhook_notifier import post_make_webhook

__all__ = [
    "fetch_feeds",
    "fetch_quotes",
    "compute_metals_spread",
    "post_make_webhook",
]
