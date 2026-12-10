"""Configuration, feed registries, and tracked symbols for the multi-agent pipeline."""

from __future__ import annotations

import os
from dataclasses import dataclass, field
from pathlib import Path

from dotenv import load_dotenv


def project_root() -> Path:
    """Return the repository root directory."""
    return Path(__file__).resolve().parents[2]


@dataclass(frozen=True)
class FeedSource:
    """RSS or Atom news source definition."""

    name: str
    url: str
    region: str


@dataclass(frozen=True)
class TickerSpec:
    """Market instrument specification for live quote collection."""

    symbol: str
    name: str
    region: str
    category: str


STOCKS_FEEDS: tuple[FeedSource, ...] = (
    FeedSource("Economic Times Markets", "https://economictimes.indiatimes.com/markets/rssfeeds/1977021501.cms", "India"),
    FeedSource("LiveMint Markets", "https://www.livemint.com/rss/markets", "India"),
    FeedSource("Moneycontrol Market Reports", "https://www.moneycontrol.com/rss/marketreports.xml", "India"),
    FeedSource("CNBC Top News & Markets", "https://www.cnbc.com/id/100003114/device/rss/rss.html", "Global"),
)

MNC_FEEDS: tuple[FeedSource, ...] = (
    FeedSource("LiveMint Companies", "https://www.livemint.com/rss/companies", "India"),
    FeedSource(
        "Google News India MNCs",
        "https://news.google.com/rss/search?q=(Reliance+OR+Tata+OR+Infosys+OR+TCS+OR+HDFC+OR+Airtel)+when:3d&hl=en-IN&gl=IN&ceid=IN:en",
        "India",
    ),
    FeedSource(
        "Google News Global MNCs",
        "https://news.google.com/rss/search?q=(Apple+OR+Nvidia+OR+Microsoft+OR+Amazon+OR+Alphabet+OR+Meta)+stock+OR+earnings+when:3d&hl=en-US&gl=US&ceid=US:en",
        "Global",
    ),
    FeedSource("Economic Times Corporate", "https://economictimes.indiatimes.com/news/company/corporate-trends/rssfeeds/13357270.cms", "India"),
)

METALS_FEEDS: tuple[FeedSource, ...] = (
    FeedSource("Economic Times Commodities", "https://economictimes.indiatimes.com/markets/commodities/rssfeeds/1808152121.cms", "India"),
    FeedSource(
        "Google News Gold & Silver India/COMEX",
        "https://news.google.com/rss/search?q=gold+silver+price+MCX+COMEX+India+when:3d&hl=en-IN&gl=IN&ceid=IN:en",
        "India & Global",
    ),
    FeedSource(
        "Google News Precious Metals Spot",
        "https://news.google.com/rss/search?q=gold+silver+ratio+spot+price+bullion+when:3d&hl=en-US&gl=US&ceid=US:en",
        "Global",
    ),
)

GEOPOLITICS_FEEDS: tuple[FeedSource, ...] = (
    FeedSource("BBC World News", "https://feeds.bbci.co.uk/news/world/rss.xml", "Global"),
    FeedSource("CNBC World News", "https://www.cnbc.com/id/100727362/device/rss/rss.html", "Global"),
    FeedSource("Al Jazeera World", "https://www.aljazeera.com/xml/rss/all.xml", "Global"),
    FeedSource(
        "Google News War & Global Markets",
        "https://news.google.com/rss/search?q=(war+OR+conflict+OR+sanctions+OR+tariffs+OR+oil+shipping)+stock+market+economy+when:3d&hl=en-US&gl=US&ceid=US:en",
        "Global",
    ),
)

INDEX_TICKERS: tuple[TickerSpec, ...] = (
    TickerSpec("^NSEI", "NIFTY 50", "India", "index"),
    TickerSpec("^BSESN", "BSE SENSEX", "India", "index"),
    TickerSpec("^GSPC", "S&P 500", "US", "index"),
    TickerSpec("^IXIC", "NASDAQ Composite", "US", "index"),
    TickerSpec("^DJI", "Dow Jones Industrial", "US", "index"),
    TickerSpec("^FTSE", "FTSE 100", "UK/Europe", "index"),
    TickerSpec("^N225", "Nikkei 225", "Japan/Asia", "index"),
)

INDIA_MNC_TICKERS: tuple[TickerSpec, ...] = (
    TickerSpec("RELIANCE.NS", "Reliance Industries", "India MNC", "mnc"),
    TickerSpec("TCS.NS", "Tata Consultancy Services", "India MNC", "mnc"),
    TickerSpec("INFY.NS", "Infosys", "India MNC", "mnc"),
    TickerSpec("HDFCBANK.NS", "HDFC Bank", "India MNC", "mnc"),
    TickerSpec("ICICIBANK.NS", "ICICI Bank", "India MNC", "mnc"),
    TickerSpec("BHARTIARTL.NS", "Bharti Airtel", "India MNC", "mnc"),
    TickerSpec("LT.NS", "Larsen & Toubro", "India MNC", "mnc"),
    TickerSpec("TMPV.NS", "Tata Motors Passenger Vehicles", "India MNC", "mnc"),
    TickerSpec("WIPRO.NS", "Wipro", "India MNC", "mnc"),
)

GLOBAL_MNC_TICKERS: tuple[TickerSpec, ...] = (
    TickerSpec("AAPL", "Apple", "Global MNC", "mnc"),
    TickerSpec("MSFT", "Microsoft", "Global MNC", "mnc"),
    TickerSpec("NVDA", "NVIDIA", "Global MNC", "mnc"),
    TickerSpec("AMZN", "Amazon", "Global MNC", "mnc"),
    TickerSpec("GOOGL", "Alphabet", "Global MNC", "mnc"),
    TickerSpec("META", "Meta Platforms", "Global MNC", "mnc"),
)

MACRO_COMMODITY_TICKERS: tuple[TickerSpec, ...] = (
    TickerSpec("BZ=F", "Brent Crude Oil", "Global Macro", "commodity"),
    TickerSpec("CL=F", "WTI Crude Oil", "Global Macro", "commodity"),
    TickerSpec("USDINR=X", "USD/INR Exchange Rate", "FX", "fx"),
)

METALS_TICKERS: tuple[TickerSpec, ...] = (
    TickerSpec("GC=F", "Gold Futures (COMEX)", "Global", "metal"),
    TickerSpec("SI=F", "Silver Futures (COMEX)", "Global", "metal"),
    TickerSpec("USDINR=X", "USD/INR Exchange Rate", "FX", "fx"),
)


@dataclass
class Settings:
    """Runtime settings resolved from environment variables and .env."""

    groq_api_key: str | None = None
    groq_model: str = "openai/gpt-oss-20b"
    make_api_key: str | None = None
    make_zone: str = "eu1.make.com"
    make_team_id: int | None = None
    make_webhook_url: str | None = None
    max_articles_per_feed: int = 8
    request_timeout_seconds: float = 12.0
    root_dir: Path = field(default_factory=project_root)

    @property
    def reports_dir(self) -> Path:
        return self.root_dir / "reports"

    @property
    def make_workflows_dir(self) -> Path:
        return self.root_dir / "make_workflows"

    @property
    def has_groq(self) -> bool:
        return bool(self.groq_api_key and self.groq_api_key.strip())

    @classmethod
    def load(cls, env_file: Path | None = None) -> "Settings":
        root = project_root()
        target_env = env_file or (root / ".env")
        if target_env.exists():
            load_dotenv(target_env, override=False)

        team_raw = os.getenv("MAKE_TEAM_ID", "").strip()
        team_id = int(team_raw) if team_raw.isdigit() else None

        raw_model = os.getenv("GROQ_MODEL", "openai/gpt-oss-20b").strip() or "openai/gpt-oss-20b"
        if raw_model == "llama-3.3-70b-versatile":
            raw_model = "openai/gpt-oss-20b"

        return cls(
            groq_api_key=os.getenv("GROQ_API_KEY", "").strip() or None,
            groq_model=raw_model,
            make_api_key=os.getenv("MAKE_API_KEY", "").strip() or None,
            make_zone=os.getenv("MAKE_ZONE", "eu1.make.com").strip() or "eu1.make.com",
            make_team_id=team_id,
            make_webhook_url=os.getenv("MAKE_WEBHOOK_URL", "").strip() or None,
            max_articles_per_feed=int(os.getenv("MAX_ARTICLES_PER_FEED", "8")),
            request_timeout_seconds=float(os.getenv("REQUEST_TIMEOUT_SECONDS", "12")),
            root_dir=root,
        )
