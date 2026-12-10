"""Headless CLI entrypoint for autonomous market agent execution and Make workflow prep."""

from __future__ import annotations

import argparse
import asyncio
import sys

from rich.console import Console
from rich.panel import Panel

from market_agent.agents.orchestrator import MarketIntelOrchestrator, render_markdown_report
from market_agent.config import Settings
from market_agent.workflows.make_blueprint import deploy_make_scenario, prepare_make_artifacts

console = Console()


def _cmd_prepare_make(settings: Settings) -> int:
    bp_path, prompts_path, errors = prepare_make_artifacts(settings)
    if errors:
        console.print(f"[red]Blueprint validation failed:[/red] {errors}")
        return 1
    webhook_bp_path = settings.make_workflows_dir / "make_free_webhook_blueprint.json"
    console.print(
        Panel.fit(
            f"[green]Make.com Workflow Prepared & Validated (Free-Plan Compatible)[/green]\n"
            f"Full 5-Agent Blueprint: {bp_path}\n"
            f"Free Webhook Blueprint: {webhook_bp_path}\n"
            f"Prompts:                {prompts_path}\n"
            f"Groq Model:             {settings.groq_model}\n"
            f"Zone:                   {settings.make_zone}",
            title="MAKE Workflow Preparation",
        )
    )
    return 0


def _cmd_run(settings: Settings, skip_make_prep: bool, no_webhook: bool) -> int:
    if not skip_make_prep:
        bp_path, _, errors = prepare_make_artifacts(settings)
        if errors:
            console.print(f"[red]Make blueprint preparation failed:[/red] {errors}")
            return 1
        console.print(f"[cyan]Prepared Make.com blueprint:[/cyan] {bp_path}")

    mode_label = f"Groq ({settings.groq_model})" if settings.has_groq else "Local Grounded Fallback (set GROQ_API_KEY for Groq LPU)"
    console.print(f"[bold]Running 4 autonomous specialist agents + coordinator[/bold] [{mode_label}]...")

    orchestrator = MarketIntelOrchestrator(settings)
    digest, md_path, json_path = asyncio.run(orchestrator.run(trigger_webhook=not no_webhook))

    console.print(
        Panel.fit(
            f"[green]Agent Execution Complete[/green]\n"
            f"Markdown Report: {md_path}\n"
            f"Latest Markdown: {settings.reports_dir / 'summary_latest.md'}\n"
            f"Latest JSON:     {json_path}",
            title="Outputs Saved",
        )
    )
    console.print()
    console.print(render_markdown_report(digest))
    return 0


def _cmd_deploy_make(settings: Settings, interval: int) -> int:
    if not settings.make_api_key or not settings.make_team_id:
        console.print(
            Panel.fit(
                "[yellow]`deploy-make` uses Make.com API v2 (which requires a paid Make Core+ plan).[/yellow]\n\n"
                "[bold]For Make.com FREE Plan (No Make API Key Needed):[/bold]\n"
                "  1. [cyan]Full Make Blueprint Import:[/cyan]\n"
                f"     Import {settings.make_workflows_dir / 'market_intel_make_blueprint.json'} in Make.com UI\n"
                "     (Scenarios -> Create a new scenario -> More (...) -> Import Blueprint),\n"
                "     then replace REPLACE_WITH_YOUR_GROQ_API_KEY in Module 1.\n\n"
                "  2. [cyan]Free Webhook Bridge (Recommended — saves Make credits):[/cyan]\n"
                f"     Import {settings.make_workflows_dir / 'make_free_webhook_blueprint.json'} in Make.com UI,\n"
                "     copy the generated Custom Webhook URL into MAKE_WEBHOOK_URL in .env,\n"
                "     and run `uv run market-agent run` — your local Groq agents automatically push\n"
                "     finished summaries into Make.com for free!",
                title="Make.com Free-Plan Alternatives",
            )
        )
        return 1

    try:
        res = asyncio.run(deploy_make_scenario(settings, interval_minutes=interval))
    except Exception as exc:
        console.print(f"[red]Make.com API deployment failed:[/red] {exc}")
        return 1
    console.print(f"[green]Scenario deployed to Make.com:[/green] {res}")
    return 0


def _cmd_doctor(settings: Settings) -> int:
    from groq import AsyncGroq

    async def _check_groq() -> tuple[bool, str]:
        if not settings.has_groq:
            return False, "GROQ_API_KEY missing in .env"
        try:
            client = AsyncGroq(api_key=settings.groq_api_key)
            models = await client.models.list()
            ids = {m.id for m in models.data}
            if settings.groq_model in ids:
                return True, f"Connected; model '{settings.groq_model}' is active"
            sample = ", ".join(sorted(ids)[:5])
            return False, f"Model '{settings.groq_model}' not enabled; available include: {sample}"
        except Exception as exc:
            return False, f"Groq check failed: {exc}"

    groq_ok, groq_msg = asyncio.run(_check_groq())
    bp_exists = (settings.make_workflows_dir / "market_intel_make_blueprint.json").exists()
    console.print(
        Panel.fit(
            f"Groq API:       {'[green]OK[/green]' if groq_ok else '[red]ISSUE[/red]'} ({groq_msg})\n"
            f"Make Blueprint: {'[green]READY[/green]' if bp_exists else '[yellow]NOT GENERATED[/yellow]'} "
            f"({settings.make_workflows_dir / 'market_intel_make_blueprint.json'})\n"
            f"Make Webhook:   {'[green]CONFIGURED[/green]' if settings.make_webhook_url else '[yellow]OPTIONAL / NOT SET (free Make Custom Webhook)[/yellow]'}\n"
            f"Make API Keys:  {'[green]SET[/green]' if (settings.make_api_key and settings.make_team_id) else '[yellow]PAID MAKE PLAN ONLY (not required for Free UI import or Webhook)[/yellow]'}",
            title="Agent Diagnostics (doctor)",
        )
    )
    return 0 if groq_ok else 1


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="market-agent",
        description="Pure headless multi-agent market, MNC, Gold-Silver & geopolitical intelligence CLI.",
    )
    sub = parser.add_subparsers(dest="command", required=True)

    run_p = sub.add_parser(
        "run",
        help="Automatically prepare Make workflow + run all autonomous agents + print/save detailed summary.",
    )
    run_p.add_argument("--skip-make-prep", action="store_true", help="Skip regenerating Make blueprint.")
    run_p.add_argument("--no-webhook", action="store_true", help="Do not POST digest to MAKE_WEBHOOK_URL.")

    sub.add_parser(
        "prepare-make",
        help="Generate and validate Make.com Scenario Blueprint JSON and Groq agent prompts.",
    )

    dep_p = sub.add_parser(
        "deploy-make",
        help="Deploy the generated blueprint directly to Make.com API v2 (requires MAKE_API_KEY & MAKE_TEAM_ID).",
    )
    dep_p.add_argument("--interval", type=int, default=360, help="Schedule interval in minutes (default: 360).")

    sub.add_parser(
        "doctor",
        help="Check Groq API key, active Groq model, and Make.com blueprint configuration safely.",
    )
    return parser


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    settings = Settings.load()

    if args.command == "prepare-make":
        return _cmd_prepare_make(settings)
    if args.command == "run":
        return _cmd_run(settings, skip_make_prep=args.skip_make_prep, no_webhook=args.no_webhook)
    if args.command == "deploy-make":
        return _cmd_deploy_make(settings, interval=args.interval)
    if args.command == "doctor":
        return _cmd_doctor(settings)
    return 1


if __name__ == "__main__":
    sys.exit(main())
