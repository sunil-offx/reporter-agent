"""Concurrent RSS and Atom feed collector with clean HTML stripping and deduplication."""

from __future__ import annotations

import asyncio
import email.utils
import html
import re
import xml.etree.ElementTree as ET
from datetime import datetime, timedelta, timezone
from typing import Iterable

import httpx

from market_agent.config import FeedSource
from market_agent.models import NewsArticle

_TAG_RE = re.compile(r"<[^>]+>")
_WS_RE = re.compile(r"\s+")
_DEFAULT_HEADERS = {
    "User-Agent": "Mozilla/5.0 (compatible; MarketIntelAgent/0.1; +https://localhost)",
    "Accept": "application/rss+xml, application/atom+xml, application/xml, text/xml;q=0.9, */*;q=0.8",
}


def _clean_text(raw: str | None, max_len: int = 360) -> str:
    if not raw:
        return ""
    unescaped = html.unescape(raw)
    stripped = _TAG_RE.sub(" ", unescaped)
    normalized = _WS_RE.sub(" ", stripped).strip()
    if len(normalized) > max_len:
        return normalized[: max_len - 3].rstrip() + "..."
    return normalized


def _local_name(tag: str) -> str:
    if "}" in tag:
        return tag.rsplit("}", 1)[-1].lower()
    return tag.lower()


def _child_text(elem: ET.Element, names: tuple[str, ...]) -> str:
    for child in elem:
        if _local_name(child.tag) in names:
            if child.text and child.text.strip():
                return child.text.strip()
            # Atom <link href="..."/>
            href = child.attrib.get("href")
            if href:
                return href.strip()
    return ""


def parse_feed_xml(xml_text: str, source: str, region: str, limit: int = 8) -> list[NewsArticle]:
    """Parse RSS 2.0 or Atom XML text into normalized NewsArticle objects."""
    try:
        root = ET.fromstring(xml_text.strip())
    except ET.ParseError:
        return []

    articles: list[NewsArticle] = []
    # Find <item> (RSS) or <entry> (Atom) anywhere under root
    candidates = [
        elem for elem in root.iter() if _local_name(elem.tag) in ("item", "entry")
    ]
    for elem in candidates[: limit * 2]:
        title = _clean_text(_child_text(elem, ("title",)), max_len=200)
        if not title:
            continue
        link = _child_text(elem, ("link", "id"))
        published = _child_text(elem, ("pubdate", "published", "updated", "date"))
        summary = _clean_text(
            _child_text(elem, ("description", "summary", "content")), max_len=320
        )
        articles.append(
            NewsArticle(
                title=title,
                source=source,
                region=region,
                url=link,
                published=published,
                summary=summary,
            )
        )
        if len(articles) >= limit:
            break
    return articles


def _parse_published_dt(raw: str) -> datetime | None:
    if not raw:
        return None
    try:
        dt = email.utils.parsedate_to_datetime(raw)
        if dt.tzinfo is None:
            dt = dt.replace(tzinfo=timezone.utc)
        return dt.astimezone(timezone.utc)
    except Exception:
        pass
    try:
        dt = datetime.fromisoformat(raw.replace("Z", "+00:00"))
        if dt.tzinfo is None:
            dt = dt.replace(tzinfo=timezone.utc)
        return dt.astimezone(timezone.utc)
    except Exception:
        return None


async def _fetch_single_feed(
    client: httpx.AsyncClient, feed: FeedSource, limit: int
) -> list[NewsArticle]:
    try:
        resp = await client.get(feed.url, headers=_DEFAULT_HEADERS, follow_redirects=True)
        resp.raise_for_status()
        return parse_feed_xml(resp.text, source=feed.name, region=feed.region, limit=limit)
    except Exception:
        return []


async def fetch_feeds(
    feeds: Iterable[FeedSource],
    max_per_feed: int = 8,
    timeout_seconds: float = 12.0,
    max_age_days: int = 5,
) -> list[NewsArticle]:
    """Concurrently fetch, recency-filter, sort newest-first, and deduplicate news articles."""
    feed_list = list(feeds)
    if not feed_list:
        return []

    async with httpx.AsyncClient(timeout=timeout_seconds) as client:
        batches = await asyncio.gather(
            *(_fetch_single_feed(client, f, max_per_feed) for f in feed_list)
        )

    cutoff = datetime.now(timezone.utc) - timedelta(days=max_age_days)
    enriched: list[tuple[float, NewsArticle]] = []
    seen_titles: set[str] = set()

    for batch in batches:
        for article in batch:
            key = re.sub(r"[^a-z0-9]+", " ", article.title.lower()).strip()
            if not key or key in seen_titles:
                continue
            dt = _parse_published_dt(article.published)
            if dt is not None and dt < cutoff:
                continue
            seen_titles.add(key)
            enriched.append((dt.timestamp() if dt is not None else 0.0, article))

    enriched.sort(key=lambda item: item[0], reverse=True)
    return [item[1] for item in enriched]
