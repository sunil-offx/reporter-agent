"""End-to-end mocked tests for orchestrator, LLM tool loop, and Markdown rendering."""

import asyncio
import json
from pathlib import Path
from types import SimpleNamespace

from market_agent.agents.orchestrator import MarketIntelOrchestrator
from market_agent.config import Settings
from market_agent.llm import AgentTool, GroqAgentClient, extract_json_object
from market_agent.models import MarketQuote, MetalsSpreadReport, NewsArticle


def test_extract_json_object_handles_fences() -> None:
    raw = 'Here is output:\n```json\n{"headline": "Test", "ok": true}\n```'
    parsed = extract_json_object(raw)
    assert parsed["headline"] == "Test"
    assert parsed["ok"] is True


def test_groq_tool_loop_mocked() -> None:
    client = GroqAgentClient(api_key="gsk_test_dummy", model="openai/gpt-oss-20b")

    tool_call = SimpleNamespace(
        id="tc_1",
        function=SimpleNamespace(name="ping_tool", arguments='{"query": "gold"}'),
    )
    resp1 = SimpleNamespace(choices=[SimpleNamespace(message=SimpleNamespace(content="", tool_calls=[tool_call]))])
    resp2 = SimpleNamespace(
        choices=[
            SimpleNamespace(
                message=SimpleNamespace(
                    content=json.dumps({"headline": "Mocked Groq Result", "items": ["gold"]}),
                    tool_calls=None,
                )
            )
        ]
    )

    calls = 0

    async def fake_create(**_kwargs):
        nonlocal calls
        calls += 1
        return resp1 if calls == 1 else resp2

    client._create_completion = fake_create  # type: ignore[method-assign]

    async def ping_handler(args: dict) -> str:
        return json.dumps({"echo": args.get("query")})

    tool = AgentTool(
        name="ping_tool",
        description="Ping test tool",
        parameters={"type": "object", "properties": {"query": {"type": "string"}}},
        handler=ping_handler,
    )
    out, used = asyncio.run(client.run_tool_loop("sys", "user", [tool]))
    assert out["headline"] == "Mocked Groq Result"
    assert used == ["ping_tool"]


def test_orchestrator_fallback_end_to_end(tmp_path: Path, monkeypatch) -> None:
    sample_quote = MarketQuote(
        symbol="^NSEI", name="NIFTY 50", region="India", category="index",
        currency="INR", price=25850.0, prev_close=25950.0, change=-100.0, change_pct=-0.39,
    )
    sample_article = NewsArticle(
        title="Markets track energy and bullion moves",
        source="TestWire",
        region="Global",
        url="https://example.com/story",
        published="2026-12-10",
        summary="Test summary",
    )
    sample_spread = MetalsSpreadReport(
        timestamp="2026-12-10 06:50 UTC",
        gold_usd_oz=3800.0,
        gold_prev_usd_oz=3801.0,
        gold_change_pct=-0.03,
        silver_usd_oz=45.45,
        silver_prev_usd_oz=45.47,
        silver_change_pct=-0.04,
        usd_inr=92.69,
        gold_silver_ratio=83.61,
        prev_gold_silver_ratio=83.59,
        gsr_change=0.02,
        usd_oz_spread=3754.55,
        performance_divergence_pct=0.01,
        gold_inr_per_10g_parity=113230.0,
        silver_inr_per_10g_parity=1354.3,
        silver_inr_per_1kg_parity=135430.0,
        gold_vs_silver_10g_inr_diff=111875.7,
        parity_note="Base parity note",
    )

    async def fake_quotes(specs, **_kwargs):
        return [
            sample_quote.model_copy(
                update={
                    "symbol": s.symbol,
                    "name": s.name,
                    "region": s.region,
                    "category": s.category,
                }
            )
            for s in specs
        ]

    async def fake_feeds(*_args, **_kwargs):
        return [sample_article]

    async def fake_spread(**_kwargs):
        return sample_spread

    import market_agent.agents.geopolitics_agent as geo_mod
    import market_agent.agents.metals_agent as met_mod
    import market_agent.agents.mnc_agent as mnc_mod
    import market_agent.agents.stocks_agent as stk_mod

    for mod in (stk_mod, mnc_mod, geo_mod):
        monkeypatch.setattr(mod, "fetch_quotes", fake_quotes)
        monkeypatch.setattr(mod, "fetch_feeds", fake_feeds)
    monkeypatch.setattr(met_mod, "compute_metals_spread", fake_spread)
    monkeypatch.setattr(met_mod, "fetch_feeds", fake_feeds)

    settings = Settings(root_dir=tmp_path, groq_api_key=None)
    orch = MarketIntelOrchestrator(settings)
    digest, md_path, json_path = asyncio.run(orch.run(trigger_webhook=False))

    assert md_path.exists()
    assert json_path.exists()
    text = md_path.read_text(encoding="utf-8")
    assert "Gold & Silver Price Difference Matrix" in text
    assert "NIFTY 50" in text
    assert "3,800.00" in text
