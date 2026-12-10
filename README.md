# Market Intel Multi-Agent System (Headless + Groq + Make.com)

Purely autonomous, headless multi-agent productivity pipeline (zero web UI or desktop app) covering:
1. **Stocks (India & Global)**: NIFTY 50, BSE SENSEX, S&P 500, NASDAQ, Dow Jones, FTSE 100, Nikkei 225 + live RSS feeds.
2. **Big MNCs (India & Global)**: Reliance, TCS, Infosys, HDFC Bank, ICICI Bank, Bharti Airtel, L&T, Tata Motors PV, Wipro + Apple, Microsoft, NVIDIA, Amazon, Alphabet, Meta.
3. **Gold & Silver Price Difference**: Live COMEX Gold (`GC=F`), Silver (`SI=F`), `USD/INR`, Gold-Silver Ratio (GSR), absolute USD/oz spread, performance divergence, and INR per 10g / 1kg base parity difference.
4. **War & World Market Impact News**: Conflict, sanctions, tariffs, shipping risks, Brent & WTI crude oil transmission + global headlines.
5. **Automated MAKE Workflow Preparation**: Generates & validates an import-ready Make.com Scenario Blueprint (`make_workflows/market_intel_make_blueprint.json`) plus Groq prompts and optional Make API v2 deployment.

## Quick Start

1. Copy `.env.example` to `.env` and add your `GROQ_API_KEY`:
   ```powershell
   Copy-Item .env.example .env
   # Set GROQ_API_KEY=gsk_... inside .env
   ```

2. Run the automated workflow preparation (Windows PowerShell `make` equivalent, or `make all` on Linux/macOS/Git Bash):
   ```powershell
   .\prepare.ps1 -Target all
   ```
   Or individually:
   ```powershell
   uv sync --extra dev
   uv run market-agent prepare-make
   uv run pytest -v
   uv run market-agent run
   ```

## Make.com Integration (Free Plan Compatible — No Make API Key Required)

Make.com API access (`deploy-make`) and Team Custom Variables (`{{var.team.*}}`) are paid Make features. On the **Make.com Free plan**, use either option below:

1. **Free Option A — Webhook Bridge (Recommended, uses ~1 Make credit per digest):**
   - Open Make.com -> **Scenarios** -> **Create a new scenario** -> **More (`...`) -> Import Blueprint** -> upload `make_workflows/make_free_webhook_blueprint.json`.
   - Click the Webhook module, copy its generated `https://hook....make.com/...` URL, and set `MAKE_WEBHOOK_URL=<that-url>` in `.env`.
   - Connect any free Make delivery module (Gmail, Slack, Telegram, Google Docs) after Module 2.
   - Now every `uv run market-agent run` automatically triggers Make.com for free.

2. **Free Option B — Full 5-Agent Blueprint Inside Make.com UI:**
   - Open Make.com -> **Scenarios** -> **Create a new scenario** -> **More (`...`) -> Import Blueprint** -> upload `make_workflows/market_intel_make_blueprint.json`.
   - Open Module 1 (`Prepare Agent Workflow Config & Groq Key`) and replace `REPLACE_WITH_YOUR_GROQ_API_KEY` with your Groq API key (`gsk_...`).

3. **Optional (Paid Make Core+ Plan Only) — Deploy via Make API v2:**
   Set `MAKE_API_KEY`, `MAKE_TEAM_ID`, and `MAKE_ZONE` in `.env`, then run `uv run market-agent deploy-make`.

## Diagnostics

Run `uv run market-agent doctor` to verify your Groq API key, active Groq model, and Make blueprint setup safely.
