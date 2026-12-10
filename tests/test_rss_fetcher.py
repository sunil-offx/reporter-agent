"""Unit tests for RSS 2.0 and Atom feed parsing and recency filtering."""

from datetime import datetime, timedelta, timezone

from market_agent.tools.rss_fetcher import _parse_published_dt, parse_feed_xml


def test_parse_rss2_strips_html_and_respects_limit() -> None:
    xml = """<?xml version="1.0" encoding="UTF-8"?>
    <rss version="2.0">
      <channel>
        <title>Test Markets</title>
        <item>
          <title>NIFTY 50 gains &amp; Reliance climbs</title>
          <link>https://example.com/a1</link>
          <pubDate>Thu, 10 Dec 2026 06:00:00 GMT</pubDate>
          <description>&lt;p&gt;Strong buying in &lt;b&gt;IT&lt;/b&gt; and energy.&lt;/p&gt;</description>
        </item>
        <item>
          <title>Second Headline</title>
          <link>https://example.com/a2</link>
        </item>
      </channel>
    </rss>"""
    items = parse_feed_xml(xml, source="ET", region="India", limit=1)
    assert len(items) == 1
    assert items[0].title == "NIFTY 50 gains & Reliance climbs"
    assert items[0].summary == "Strong buying in IT and energy."
    assert items[0].url == "https://example.com/a1"


def test_parse_atom_and_invalid_xml() -> None:
    atom = """<?xml version="1.0" encoding="utf-8"?>
    <feed xmlns="http://www.w3.org/2005/Atom">
      <entry>
        <title>NVIDIA expands AI cluster</title>
        <link href="https://example.com/nvda"/>
        <updated>2026-12-10T05:00:00Z</updated>
        <summary>New hyperscaler orders.</summary>
      </entry>
    </feed>"""
    items = parse_feed_xml(atom, source="Wire", region="Global", limit=5)
    assert len(items) == 1
    assert items[0].url == "https://example.com/nvda"

    assert parse_feed_xml("<not-valid", source="Bad", region="Global") == []


def test_parse_published_dt_handles_rfc822_and_iso() -> None:
    now = datetime.now(timezone.utc)
    rfc = now.strftime("%a, %d %b %Y %H:%M:%S GMT")
    iso = (now - timedelta(days=1)).isoformat()
    assert _parse_published_dt(rfc) is not None
    assert _parse_published_dt(iso) is not None
    assert _parse_published_dt("not-a-date") is None
