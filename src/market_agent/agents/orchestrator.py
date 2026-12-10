"""Coordinator Agent: orchestrates specialist agents, synthesizes executive summary, renders Markdown/JSON."""

from __future__ import annotations

import asyncio
import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from market_agent.agents.geopolitics_agent import GeopoliticsAgent
from market_agent.agents.metals_agent import MetalsAgent
from market_agent.agents.mnc_agent import MNCAgent
from market_agent.agents.stocks_agent import StocksAgent
from market_agent.config import Settings
from market_agent.llm import GroqAgentClient
from market_agent.models import AgentFinding, ExecutiveDigest
from market_agent.tools.webhook_notifier import post_make_webhook


class MarketIntelOrchestrator:
    """Headless multi-agent coordinator that runs all domain agents and builds the final brief."""

    def __init__(self, settings: Settings) -> None:
        self.settings = settings
        self.llm = GroqAgentClient(api_key=settings.groq_api_key, model=settings.groq_model)
        self.stocks_agent = StocksAgent(settings, self.llm)
        self.mnc_agent = MNCAgent(settings, self.llm)
        self.metals_agent = MetalsAgent(settings, self.llm)
        self.geopolitics_agent = GeopoliticsAgent(settings, self.llm)

    async def run(self, trigger_webhook: bool = True) -> tuple[ExecutiveDigest, Path, Path]:
        """Run all 4 specialist agents concurrently, synthesize executive brief, and save artifacts."""
        stocks, mncs, metals, geopolitics = await asyncio.gather(
            self.stocks_agent.run(),
            self.mnc_agent.run(),
            self.metals_agent.run(),
            self.geopolitics_agent.run(),
        )

        digest = await self._synthesize_executive_digest(stocks, mncs, metals, geopolitics)
        markdown_text = render_markdown_report(digest)

        reports_dir = self.settings.reports_dir
        reports_dir.mkdir(parents=True, exist_ok=True)
        stamp = datetime.now(timezone.utc).strftime("%Y-%m-%d_%H%M%S")
        md_path = reports_dir / f"summary_{stamp}.md"
        latest_md = reports_dir / "summary_latest.md"
        latest_json = reports_dir / "digest_latest.json"

        md_path.write_text(markdown_text, encoding="utf-8")
        latest_md.write_text(markdown_text, encoding="utf-8")
        latest_json.write_text(digest.model_dump_json(indent=2), encoding="utf-8")

        if trigger_webhook and self.settings.make_webhook_url:
            await post_make_webhook(
                self.settings.make_webhook_url,
                digest,
                markdown_text,
                timeout_seconds=self.settings.request_timeout_seconds,
            )

        return digest, md_path, latest_json

    async def _synthesize_executive_digest(
        self,
        stocks: AgentFinding,
        mncs: AgentFinding,
        metals: AgentFinding,
        geopolitics: AgentFinding,
    ) -> ExecutiveDigest:
        generated_at = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M UTC")
        if self.llm.is_enabled:
            compact_input = {
                "stocks": {
                    "headline": stocks.headline,
                    "takeaways": stocks.key_takeaways[:6],
                    "risks": stocks.risks_and_signals,
                    "summary": stocks.narrative_summary,
                },
                "mncs": {
                    "headline": mncs.headline,
                    "takeaways": mncs.key_takeaways[:6],
                    "risks": mncs.risks_and_signals,
                    "summary": mncs.narrative_summary,
                },
                "metals": {
                    "headline": metals.headline,
                    "takeaways": metals.key_takeaways,
                    "metrics": metals.metrics,
                    "summary": metals.narrative_summary,
                },
                "geopolitics": {
                    "headline": geopolitics.headline,
                    "takeaways": geopolitics.key_takeaways[:6],
                    "risks": geopolitics.risks_and_signals,
                    "summary": geopolitics.narrative_summary,
                },
            }
            system_prompt = (
                "You are the Chief Market Intelligence Coordinator Agent. Synthesize the 4 specialist agent reports "
                "into an executive cross-market brief covering stocks, big India/Global MNCs, Gold & Silver price difference, "
                "and war/geopolitical world market impact. Never invent numbers not present in the agent reports. "
                "Respond ONLY with JSON: "
                '{"overall_headline": string, "executive_summary": string, '
                '"cross_market_correlations": [string], "actionable_watchlist": [string]}.'
            )
            try:
                res = await self.llm.complete_json(
                    system_prompt=system_prompt,
                    user_prompt=json.dumps(compact_input, ensure_ascii=False),
                    max_tokens=2000,
                )
                return ExecutiveDigest(
                    generated_at=generated_at,
                    execution_mode=f"groq:{self.llm.model}",
                    groq_model=self.llm.model,
                    overall_headline=str(res.get("overall_headline") or "Global & India Market Intelligence Brief"),
                    executive_summary=str(res.get("executive_summary") or ""),
                    cross_market_correlations=[str(x) for x in res.get("cross_market_correlations", [])],
                    actionable_watchlist=[str(x) for x in res.get("actionable_watchlist", [])],
                    stocks=stocks,
                    mncs=mncs,
                    metals=metals,
                    geopolitics=geopolitics,
                )
            except Exception:
                pass

        return self._fallback_executive_digest(generated_at, stocks, mncs, metals, geopolitics)

    def _fallback_executive_digest(
        self,
        generated_at: str,
        stocks: AgentFinding,
        mncs: AgentFinding,
        metals: AgentFinding,
        geopolitics: AgentFinding,
    ) -> ExecutiveDigest:
        m = metals.metrics
        spread_line = (
            f"Gold ${m.get('gold_usd_oz')}/oz vs Silver ${m.get('silver_usd_oz')}/oz "
            f"(GSR {m.get('gold_silver_ratio')}x, 10g INR parity diff Rs {m.get('gold_vs_silver_10g_inr_diff')})"
            if m.get("gold_usd_oz")
            else metals.headline
        )
        summary = (
            f"{stocks.narrative_summary}\n\n"
            f"{mncs.narrative_summary}\n\n"
            f"{metals.narrative_summary}\n\n"
            f"{geopolitics.narrative_summary}"
        ).strip()

        correlations = [
            f"Equities vs Bullion: {stocks.headline} | {spread_line}",
            f"Corporate & Macro Link: {mncs.headline} alongside {geopolitics.headline}",
        ]
        watchlist = [
            "Monitor Brent Crude and USD/INR sensitivity for Indian equities and imported inflation.",
            "Watch Gold-Silver Ratio (GSR) shifts to gauge safe-haven vs industrial demand rotation.",
            "Track top Indian & Global MNC earnings/capex headlines for sector leadership changes.",
        ]

        return ExecutiveDigest(
            generated_at=generated_at,
            execution_mode="local-grounded-analytical",
            groq_model=self.settings.groq_model,
            overall_headline=f"Market Intelligence Brief ({generated_at}) — {stocks.headline}",
            executive_summary=summary,
            cross_market_correlations=correlations,
            actionable_watchlist=watchlist,
            stocks=stocks,
            mncs=mncs,
            metals=metals,
            geopolitics=geopolitics,
        )


def _render_quote_table(title: str, raw_quotes: list[dict[str, Any]]) -> list[str]:
    if not raw_quotes:
        return []
    lines = [
        f"#### {title}",
        "",
        "| Instrument | Symbol | Price | Prev Close | Daily Change |",
        "|---|---|---:|---:|---:|",
    ]
    for q in raw_quotes:
        sign = "+" if float(q["change_pct"]) >= 0 else ""
        lines.append(
            f"| {q['name']} | `{q['symbol']}` | {q['price']:,.2f} {q['currency']} | "
            f"{q['prev_close']:,.2f} | {sign}{q['change_pct']:.2f}% |"
        )
    lines.append("")
    return lines


def _render_section(finding: AgentFinding) -> list[str]:
    lines = [
        f"## {finding.domain}",
        f"*Agent:* `{finding.agent_name}` | *Mode:* `{finding.execution_mode}` | *Tools:* {', '.join(finding.tools_used)}",
        "",
        f"### {finding.headline}",
        "",
        finding.narrative_summary,
        "",
    ]
    if finding.key_takeaways:
        lines.append("**Key Takeaways**")
        for item in finding.key_takeaways:
            lines.append(f"- {item}")
        lines.append("")
    if finding.risks_and_signals:
        lines.append("**Risks & Market Signals**")
        for item in finding.risks_and_signals:
            lines.append(f"- {item}")
        lines.append("")

    # Structured tables where applicable
    if "quotes" in finding.metrics:
        lines.extend(_render_quote_table("Tracked Index Benchmarks", finding.metrics["quotes"]))
    if "india_mncs" in finding.metrics:
        lines.extend(_render_quote_table("Big Indian MNCs", finding.metrics["india_mncs"]))
    if "global_mncs" in finding.metrics:
        lines.extend(_render_quote_table("Big Global MNCs", finding.metrics["global_mncs"]))
    if "macro_quotes" in finding.metrics:
        lines.extend(_render_quote_table("Macro Energy & FX Transmission", finding.metrics["macro_quotes"]))
    if "gold_usd_oz" in finding.metrics:
        m = finding.metrics
        lines.extend([
            "#### Gold & Silver Price Difference Matrix",
            "",
            "| Metric | Value |",
            "|---|---|",
            f"| Gold Futures (`GC=F`) | ${m['gold_usd_oz']:,.2f}/oz ({m['gold_change_pct']:+.2f}%) |",
            f"| Silver Futures (`SI=F`) | ${m['silver_usd_oz']:,.3f}/oz ({m['silver_change_pct']:+.2f}%) |",
            f"| Absolute Spread (Gold - Silver USD/oz) | **${m['usd_oz_spread']:,.2f}/oz** |",
            f"| Gold-Silver Ratio (GSR) | **{m['gold_silver_ratio']:.2f}x** (prev {m['prev_gold_silver_ratio']:.2f}x, {m['gsr_change']:+.2f}) |",
            f"| Performance Divergence (Gold - Silver pp) | {m['performance_divergence_pct']:+.2f} pp |",
            f"| USD/INR (`USDINR=X`) | Rs {m['usd_inr']:.4f} |",
            f"| Gold INR Parity (per 10g, pre-duty/GST) | Rs {m['gold_inr_per_10g_parity']:,.2f} |",
            f"| Silver INR Parity (per 10g / per 1kg, pre-duty/GST) | Rs {m['silver_inr_per_10g_parity']:,.2f} / Rs {m['silver_inr_per_1kg_parity']:,.2f} |",
            f"| **Gold vs Silver 10g INR Difference** | **Rs {m['gold_vs_silver_10g_inr_diff']:,.2f}** |",
            "",
        ])

    if finding.top_stories:
        lines.append("**Top Collected News Headlines**")
        for story in finding.top_stories[:6]:
            pub = f" ({story.published})" if story.published else ""
            if story.url:
                lines.append(f"- [{story.title}]({story.url}) — *{story.source}*{pub}")
            else:
                lines.append(f"- {story.title} — *{story.source}*{pub}")
        lines.append("")
    return lines


def render_markdown_report(digest: ExecutiveDigest) -> str:
    """Render a comprehensive Markdown intelligence report from an ExecutiveDigest."""
    lines: list[str] = [
        f"# {digest.overall_headline}",
        "",
        f"**Generated:** {digest.generated_at} | **Coordinator Mode:** `{digest.execution_mode}` | **Configured Groq Model:** `{digest.groq_model}`",
        "",
        "## Executive Summary",
        "",
        digest.executive_summary,
        "",
    ]
    if digest.cross_market_correlations:
        lines.append("### Cross-Market Correlations")
        for corr in digest.cross_market_correlations:
            lines.append(f"- {corr}")
        lines.append("")
    if digest.actionable_watchlist:
        lines.append("### Agent Watchlist")
        for item in digest.actionable_watchlist:
            lines.append(f"- {item}")
        lines.append("")

    for finding in (digest.stocks, digest.mncs, digest.metals, digest.geopolitics):
        lines.extend(_render_section(finding))

    return "\n".join(lines).strip() + "\n"
