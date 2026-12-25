<div align="center">

# Reporter Agent

<!-- codex-readme-refresh -->

## Project overview

Headless multi-agent market and geopolitical intelligence pipeline delivering reports through CLI, Make.com, and Telegram.

This README is organized to make setup, usage, architecture, and project details easier to find. See the sections below for the implementation and documentation.

## Contents

- [Why Reporter Agent](#why-reporter-agent)
- [Architecture](#architecture)
- [Specialist Agent Matrix](#specialist-agent-matrix)
- [Engineering Decisions & Production Hardening](#engineering-decisions-production-hardening)
- [Live Output Snapshot](#live-output-snapshot)
- [Gold & Silver Price Difference Matrix (Live Run Sample)](#gold-silver-price-difference-matrix-live-run-sample)
- [Telegram Cloud Delivery Preview](#telegram-cloud-delivery-preview)
- [Quickstart & Deployment Guides](#quickstart-deployment-guides)
- [Verification & Project Structure](#verification-project-structure)


**Autonomous Headless Multi-Agent Market, Bullion, MNC & Geopolitical Intelligence System**

[![Python 3.11+](https://img.shields.io/badge/Python-3.11%2B-3776AB?style=flat-square&logo=python&logoColor=white)](https://www.python.org/)
[![Groq LPU](https://img.shields.io/badge/Groq-gpt--oss--20b%20%2B%20qwen3.8--27b-F55036?style=flat-square)](https://groq.com/)
[![Make.com Free Tier](https://img.shields.io/badge/Make.com-Free--Tier%20Blueprint-6D00CC?style=flat-square&logo=make&logoColor=white)](https://www.make.com/)
[![Telegram Delivery](https://img.shields.io/badge/Telegram-Bot%20Alerts-26A5E4?style=flat-square&logo=telegram&logoColor=white)](https://core.telegram.org/bots)
[![Tests](https://img.shields.io/badge/Pytest-12%20Passed-2EA44F?style=flat-square&logo=pytest&logoColor=white)](./tests)
[![Interface](https://img.shields.io/badge/UI-Zero--UI%20Headless%20Agent-111827?style=flat-square)](#-architecture)

*No web dashboard, no manual browser polling — pure autonomous specialist agents that gather live market quotes, RSS wires, and precious-metal spreads, synthesize cross-market intelligence on Groq LPUs, and deliver daily briefings via CLI or Make.com + Telegram.*

</div>

---

## Why Reporter Agent

Most news aggregators either wrap a generic RSS scraper in a heavy web app or fail under cloud rate limits and LLM hallucinations. **Reporter Agent** is engineered as a **zero-UI, dual-engine autonomous pipeline** covering four interdependent intelligence domains:

1. **Equities & Indices (India & Global):** `NIFTY 50`, `BSE SENSEX`, `S&P 500`, `NASDAQ`, `Dow Jones`, `FTSE 100`, `Nikkei 225` + live market wires.
2. **Big MNCs (India & Global):** `Reliance`, `TCS`, `Infosys`, `HDFC Bank`, `ICICI Bank`, `Bharti Airtel`, `L&T`, `Tata Motors PV`, `Wipro`, `NVIDIA`, `Apple`, `Microsoft`, `Amazon`, `Alphabet`, `Meta`.
3. **Gold & Silver Price Difference:** Live `COMEX` Gold (`GC=F`), Silver (`SI=F`), and `USD/INR` FX (`USDINR=X`) -> deterministic USD/oz spread, **Gold-Silver Ratio (GSR)**, daily divergence, and Indian `10g` / `1kg` base parity.
4. **War & World Market Impact:** Geopolitical conflicts, tariffs, sanctions, shipping risks, and `Brent` (`BZ=F`) / `WTI` (`CL=F`) crude transmission.

---

## Architecture

Reporter Agent runs in **two interoperable headless modes** generated from one codebase: a local **async Groq tool-calling CLI** and a **31-module Make.com Free-Tier Scenario Blueprint** (`market_intel_make_blueprint.json`).

```mermaid
flowchart TB
    Trigger["Headless Trigger: CLI / Make.com Cloud Schedule"] --> Engine{"Execution Engine"}

    Engine -->|"Local CLI: market-agent run"| Orch["MarketIntelOrchestrator (Async Coordinator)"]
    Orch --> SA["StocksAgent (Groq Tool Loop)"]
    Orch --> MA["MNCAgent (Groq Tool Loop)"]
    Orch --> BMA["MetalsAgent (Deterministic Parity + Groq)"]
    Orch --> GA["GeopoliticsAgent (Groq Tool Loop)"]
    SA & MA & BMA & GA --> Synth["Executive Synthesis + Correlation Engine"]
    Synth --> Files["reports/summary_latest.md & digest_latest.json"]
    Synth -.->|"Optional Webhook"| MakeHook["Make.com Free Webhook Bridge"]

    Engine -->|"Cloud Automation: Make.com Free Tier"| M1["Module 1: Execution Config & Groq Key"]
    M1 --> Router["Module 2: BasicRouter (5 Sequential Routes)"]
    Router --> R1["Route 1: ET Markets RSS + TextAggregator + NIFTY/S&P + gpt-oss-20b"]
    Router --> R2["Route 2: LiveMint + CNBC Tech RSS + TextAggregator + gpt-oss-20b"]
    Router --> R3["Route 3: GC=F + SI=F + USDINR=X + Spread Formulas + gpt-oss-20b"]
    Router --> R4["Route 4: Brent BZ=F + BBC/CNBC World RSS + gpt-oss-20b"]
    R1 & R2 & R3 & R4 --> R5["Route 5: GetVariables -> Sleep 5s -> qwen3.8-27b Coordinator"]
    R5 --> TG["Telegram Bot (Plain Text <= 3950 chars)"]
```

---

## Specialist Agent Matrix

| Agent | Domain Coverage | Live Tools & Data Feeds | Output Artifacts |
|---|---|---|---|
| `StocksAgent` | India & global equity indices | `fetch_index_quotes` (`^NSEI`, `^BSESN`, `^GSPC`, `^IXIC`, `^DJI`, `^FTSE`, `^N225`), `fetch_stocks_news` | Index table, sector drivers, regional divergence |
| `MNCAgent` | 9 Indian MNCs + 6 Global MNCs | `fetch_mnc_quotes`, `fetch_mnc_news` (LiveMint, ET Corporate, CNBC Tech, Google News `when:3d`) | Gainers/laggards (`>=1.5%` flags), deals & AI capex |
| `MetalsAgent` | Gold vs Silver price difference | `compute_gold_silver_spread` (`GC=F`, `SI=F`, `USDINR=X`), `fetch_metals_news` (ET Commodities) | USD/oz spread, GSR, performance pp gap, INR `10g`/`1kg` parity |
| `GeopoliticsAgent` | War, sanctions, tariffs & crude oil | `fetch_macro_commodity_quotes` (`BZ=F`, `CL=F`, `USDINR=X`), `fetch_geopolitics_news` (BBC, CNBC, Al Jazeera) | Energy/FX transmission & macro risk signals |
| `MarketIntelOrchestrator` | Cross-market synthesis | Async fan-out (`asyncio.gather`) + coordinator reasoning + Make webhook notifier | Timestamped Markdown brief, JSON digest, Make blueprints |

---

## Engineering Decisions & Production Hardening

Every design detail below was built to solve real-world production failures encountered while running LLM agents on free-tier inference and cloud workflow engines:

- **Reasoning-Token Exhaustion Fix (`openai/gpt-oss-20b`):** Reasoning models count internal thinking tokens inside `max_completion_tokens`, causing default runs to burn all `1200` tokens on reasoning and return empty `content: ""`. Both [llm.py](./src/market_agent/llm.py) and [make_blueprint.py](./src/market_agent/workflows/make_blueprint.py) enforce `reasoning_effort: "low"` and `ifempty(...)` fallbacks so briefs never arrive blank.
- **Per-Model `8,000` TPM Rate-Limit Isolation:** Because Groq enforces `8,000` Tokens-Per-Minute per model bucket, running 4 specialists + a coordinator back-to-back on one model triggers `429 Rate Limit`. The Make blueprint isolates the 4 concise specialists on `openai/gpt-oss-20b` (`max_completion_tokens: 650`, `< 120` words each) and routes the Chief Coordinator (`Module 51`) to `qwen/qwen3.8-27b` (`max_completion_tokens: 1100`) after a `5s` `util:FunctionSleep` buffer and `substring(...; 0; 900)` input caps.
- **Zero-Hallucination Bullion Math:** LLMs never compute financial ratios directly. [metals_pricing.py](./src/market_agent/tools/metals_pricing.py) and Make `Module 33` compute `Gold-Silver Ratio`, `USD/oz` spread, and INR `10g` / `1kg` base parity (`1 troy oz = 31.1034768 g`) deterministically before synthesis, rounding parity values prior to subtraction so displayed tables match to the exact paisa.
- **Make.com Free-Plan & Bundle Engineering:**
  - Eliminated paid-only Make API v2 calls and `{{var.team.*}}` custom variables; uses built-in `util:SetVariables` (`scope: "execution"`) and `util:GetVariables` (`mapper.variables`).
  - Wrapped every RSS collector in `util:TextAggregator` to collapse `6` article bundles into `1` bundle (preventing `6x6 = 36` runaway Groq calls).
  - Escaped quotes, backslashes, and newlines via a post-serialization Make IML renderer (`_render_iml_json_body`) so live news headlines never break raw JSON HTTP bodies.
  - Replaced `news.google.com` inside Make cloud routes with direct publisher feeds (`ET Markets`, `LiveMint Companies`, `CNBC Tech`, `BBC World`, `CNBC World`) after diagnosing Google News `429` blocks on Make's shared cloud IPs.
- **Graceful LLM Degradation:** If `run_tool_loop` fails on strict tool-calling models or `GROQ_API_KEY` is omitted, [base.py](./src/market_agent/agents/base.py) pre-collects grounded live quotes/RSS headlines and recovers via single-turn `complete_json` or deterministic analytical synthesis.

---

## Live Output Snapshot

Verified run generated via `uv run market-agent run` in `groq:openai/gpt-oss-20b` mode (`2026-12-10 09:06 UTC`):

### Gold & Silver Price Difference Matrix (Live Run Sample)

| Metric | Live Captured Value |
|---|---|
| Gold Futures (`GC=F`) | `$3,792.00/oz` (`-0.26%`) |
| Silver Futures (`SI=F`) | `$45.130/oz` (`-0.74%`) |
| Absolute Spread (`Gold - Silver USD/oz`) | **`$3,746.87/oz`** |
| Gold-Silver Ratio (`GSR`) | **`84.02x`** (prev `83.62x`, `+0.41`) |
| Performance Divergence (`Gold - Silver pp`) | `+0.48 pp` |
| USD/INR (`USDINR=X`) | `Rs 92.7850` |
| Gold INR Parity (`per 10g`, pre-duty/GST) | `Rs 113,119.42` |
| Silver INR Parity (`per 10g / per 1kg`, pre-duty/GST) | `Rs 1,346.28 / Rs 134,627.62` |
| **Gold vs Silver 10g INR Difference** | **`Rs 111,773.14`** |

### Telegram Cloud Delivery Preview

```text
Market & Geopolitics Agent Brief (2026-12-10T09:06:00.000Z)

1. Stocks (India & Global): NIFTY 50 (-0.8%) & SENSEX (-0.7%) dipped on mutual fund
   outflows while NASDAQ (+0.16%) and Nikkei 225 (+0.77%) held firm.
2. Big MNCs: NVIDIA (+2.28%) led US tech as Microsoft (-3.98%) pulled back; TCS signed a
   multi-year AI/IT deal with Agfa while Amazon expanded India AI & export investments.
3. Gold & Silver Difference: Gold $3,792.00/oz vs Silver $45.13/oz (Spread $3,746.87/oz,
   GSR 84.02x; INR 10g parity diff Rs 111,773.14) amid hawkish Fed rate pressure.
4. War & Macro Risk: Brent ($89.63) and WTI ($81.86) eased slightly while USD/INR moved
   to 92.79; Strait of Hormuz & tariff watch remain active triggers.
```

---

## Quickstart & Deployment Guides

<details>
<summary><strong>Option A: Local Headless Python CLI (Groq LPU + Markdown/JSON Digests)</strong></summary>

1. **Configure Environment:**
   ```powershell
   Copy-Item .env.example .env
   # Add your GROQ_API_KEY=gsk_... inside .env (default model: openai/gpt-oss-20b)
   ```

2. **Prepare Workflow, Run Tests & Execute Live Collection:**
   ```powershell
   # Windows PowerShell (Make-equivalent runner)
   .\prepare.ps1 -Target all
   ```
   Or on Linux/macOS/Git Bash with GNU `make`:
   ```bash
   make all
   ```

3. **Individual Commands:**
   ```powershell
   uv sync --extra dev
   uv run market-agent doctor        # Verify Groq API key, active model, and Make blueprints
   uv run market-agent prepare-make  # Generate & validate Make.com JSON blueprints
   uv run pytest -v                  # Run unit test suite (12/12 tests)
   uv run market-agent run           # Run 4 specialist agents + coordinator -> reports/
   ```

</details>

<details>
<summary><strong>Option B: Make.com Free-Tier 5-Route Cloud Workflow + Telegram Bot (Runs 24/7 with PC Off)</strong></summary>

1. **Import Blueprint:**
   - Open Make.com -> **Scenarios** -> **Create a new scenario** -> **More (`...`) -> Import Blueprint**.
   - Select [`make_workflows/market_intel_make_blueprint.json`](./make_workflows/market_intel_make_blueprint.json) (`31` modules).
2. **Add Groq Key:**
   - Open **Module `1` (`STEP 1 - Paste Groq API Key Here`)** and replace `REPLACE_WITH_YOUR_GROQ_API_KEY` with your `gsk_...` key.
3. **Connect Telegram Delivery:**
   - Create a bot via `@BotFather` (`/newbot`), message your bot **Start**, and obtain your numeric `Chat ID` via `https://api.telegram.org/bot<TOKEN>/getUpdates`.
   - Click `+` after **Module `52` (`Final Executive Summary Output`)** -> **Telegram Bot -> Send a Text Message or a Reply**.
   - Leave **Parse Mode** blank (plain text prevents entity parse errors) and set **Text** to:
     ```text
     Market & Geopolitics Agent Brief ({{52.generated_at}})

     {{substring(52.final_executive_summary; 0; 3950)}}
     ```
4. **Schedule Within Free Tier:**
   - Toggle **Scheduling** to **ON** -> **Every day** (e.g., `08:30` IST). At ~`32` operations/run, once daily uses ~`960` credits/month, fitting within Make's `1,000` free monthly credits.

</details>

<details>
<summary><strong>Option C: Free Webhook Bridge (Zero-Credit Local Collection -> Make.com Push)</strong></summary>

If you want multiple briefings per day (`2–10x/day`) using minimal Make credits:
1. Import [`make_workflows/make_free_webhook_blueprint.json`](./make_workflows/make_free_webhook_blueprint.json) in Make.com UI.
2. Copy the generated `CustomWebHook` URL into `MAKE_WEBHOOK_URL=` inside `.env`.
3. Attach Telegram/Gmail/Slack after Module `2` in Make.com — every `uv run market-agent run` pushes the completed digest automatically (`~3–4` Make credits per delivery).

*(Optional: Paid Make Core+ users with `MAKE_API_KEY` and `MAKE_TEAM_ID` can upload blueprints programmatically via `uv run market-agent deploy-make`.)*

</details>

---

## Verification & Project Structure

All blueprint validators, bullion parity formulas, RSS/Atom parsers, Groq tool-loop mocks, and end-to-end orchestrator fallbacks are covered by automated unit tests (`uv run pytest -v`):

- [`tests/test_make_blueprint.py`](./tests/test_make_blueprint.py) — validates module IDs, `BasicRouter` 5-route structure, `TextAggregator` feeders, `GetVariables` keys, `HTTP` v3 boolean fields (`useQuerystring`, `useMtls`, `gzip`), Make IML escaping, and Free-tier compliance.
- [`tests/test_metals_pricing.py`](./tests/test_metals_pricing.py) — verifies `USD/oz` spread, Gold-Silver Ratio, INR `10g`/`1kg` parity, and invalid-input guards.
- [`tests/test_rss_fetcher.py`](./tests/test_rss_fetcher.py) — verifies RSS 2.0 / Atom parsing, HTML stripping, malformed XML resilience, and RFC822/ISO recency filtering.
- [`tests/test_orchestrator.py`](./tests/test_orchestrator.py) — verifies fenced JSON extraction, mocked Groq `run_tool_loop` execution, and end-to-end Markdown/JSON report generation.

```text
reporter-agent/
├── pyproject.toml                       # Package metadata & `market-agent` CLI entrypoint
├── Makefile / prepare.ps1               # Cross-platform automation targets
├── .env.example                         # Safe config template (.env is gitignored)
├── make_workflows/
│   ├── market_intel_make_blueprint.json # Full 5-route Make.com Free-Tier blueprint (31 modules)
│   ├── make_free_webhook_blueprint.json # Lightweight Free Webhook receiver blueprint
│   └── make_agent_prompts.json          # System prompts & Groq endpoint spec
├── src/market_agent/
│   ├── cli.py                           # Headless CLI (run, prepare-make, deploy-make, doctor)
│   ├── config.py                        # Feed registries, verified tickers & env settings
│   ├── llm.py                           # AsyncGroq tool-calling loop & JSON extractor
│   ├── models.py                        # Pydantic contracts across agents and tools
│   ├── agents/
│   │   ├── base.py                      # Autonomous tool-loop + single-turn recovery + fallback
│   │   ├── common.py                    # Shared tool factories & compact serializers
│   │   ├── stocks_agent.py              # India & global equity indices specialist
│   │   ├── mnc_agent.py                 # Indian & global MNC specialist
│   │   ├── metals_agent.py              # Gold vs Silver price difference specialist
│   │   ├── geopolitics_agent.py         # War, sanctions & crude oil risk specialist
│   │   └── orchestrator.py              # Concurrent coordinator & Markdown/JSON renderer
│   ├── tools/
│   │   ├── rss_fetcher.py               # Async RSS/Atom parser with 5-day recency filter
│   │   ├── market_quotes.py             # Live Yahoo Finance v8 concurrent quote fetcher
│   │   ├── metals_pricing.py            # Deterministic GSR & INR bullion parity calculator
│   │   └── webhook_notifier.py          # Make.com Custom Webhook dispatcher
│   └── workflows/
│       └── make_blueprint.py            # Blueprint generator, structural validator & API deployer
├── tests/                               # 12 unit tests (pytest)
└── reports/                             # Generated timestamped Markdown & JSON digests
```
