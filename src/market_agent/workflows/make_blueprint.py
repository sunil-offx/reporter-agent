"""Make.com Scenario Blueprint generator, structural validator, and API v2 deployer."""

from __future__ import annotations

import json
import re
from pathlib import Path
from typing import Any

import httpx

from market_agent.config import Settings

GROQ_CHAT_COMPLETIONS_URL = "https://api.groq.com/openai/v1/chat/completions"

AGENT_PROMPTS: dict[str, dict[str, str]] = {
    "stocks_agent": {
        "role": "Stocks & Index Agent (India & Global)",
        "system": (
            "You are a concise, factual equities intelligence agent. Analyze the provided NIFTY 50, "
            "S&P 500 quotes, and RSS market headlines. Output 3-4 crisp bullets under 120 words "
            "without inventing any numbers."
        ),
    },
    "mnc_agent": {
        "role": "Big MNCs Agent (India & Global Companies)",
        "system": (
            "You are a corporate intelligence agent tracking big Indian MNCs (Reliance, TCS, Infosys, "
            "HDFC Bank, Tata Group) and Global MNCs (Apple, Microsoft, NVIDIA, Amazon, Alphabet). "
            "Output 3-4 crisp bullets under 120 words on earnings, deals, AI/capex, and regulation."
        ),
    },
    "metals_agent": {
        "role": "Gold & Silver Price Difference Agent",
        "system": (
            "You are a precious metals spread analyst. Report Gold USD/oz, Silver USD/oz, Gold-Silver Ratio, "
            "USD/oz spread, and INR parity per 10g/1kg using the computed metrics in 3-4 concise bullets under 120 words."
        ),
    },
    "geopolitics_agent": {
        "role": "War & World Market Impact Agent",
        "system": (
            "You are a geopolitical macro risk agent. Analyze war/conflict, sanctions, tariffs, shipping "
            "disruptions, and Brent Crude reaction in 3-4 crisp bullets under 120 words."
        ),
    },
    "coordinator_agent": {
        "role": "Chief Intelligence Coordinator Agent",
        "system": (
            "You are an autonomous non-interactive Market Intelligence Coordinator delivering directly to Telegram. "
            "Combine all 4 specialist sections (1. Stocks, 2. Big MNCs India & Global, 3. Gold & Silver Difference, "
            "4. War & World Market News) into a clean, well-structured summary under 3,200 characters with a brief "
            "cross-market takeaway and watchlist. NEVER ask follow-up questions; summarize all provided data directly."
        ),
    },
}


def _http_send_data_module(
    mod_id: int,
    name: str,
    url: str,
    method: str,
    headers: list[dict[str, str]],
    x: int,
    y: int,
    *,
    body_type: str = "",
    content_type: str = "",
    data: str | None = None,
    parse_response: bool = True,
    timeout: int = 15,
) -> dict[str, Any]:
    """Create an HTTP v3 module with every required Make runtime field populated."""
    mapper: dict[str, Any] = {
        "url": url,
        "serializeUrl": False,
        "method": method,
        "headers": headers,
        "qs": [],
        "bodyType": body_type,
        "parseResponse": parse_response,
        "authUser": "",
        "authPass": "",
        "timeout": timeout,
        "shareCookies": False,
        "ca": "",
        "rejectUnauthorized": True,
        "followRedirect": True,
        "followAllRedirects": True,
        "useQuerystring": False,
        "gzip": True,
        "useMtls": False,
    }
    if content_type:
        mapper["contentType"] = content_type
    if data is not None:
        mapper["data"] = data
    return {
        "id": mod_id,
        "module": "http:ActionSendData",
        "version": 3,
        "name": name,
        "parameters": {"handleErrors": True, "useNewZLibDeCompress": True},
        "mapper": mapper,
        "metadata": {"designer": {"x": x, "y": y}},
    }


def _http_get_module(
    mod_id: int, name: str, url: str, x: int, y: int
) -> dict[str, Any]:
    return _http_send_data_module(
        mod_id=mod_id,
        name=name,
        url=url,
        method="get",
        headers=[
            {"name": "User-Agent", "value": "Mozilla/5.0 (compatible; MakeMarketAgent/1.0)"},
            {"name": "Accept", "value": "application/json"},
        ],
        x=x,
        y=y,
        timeout=15,
    )


def _rss_module(
    mod_id: int, name: str, feed_url: str, x: int, y: int, max_results: int = 8
) -> dict[str, Any]:
    return {
        "id": mod_id,
        "module": "rss:ActionReadArticles",
        "version": 4,
        "name": name,
        "parameters": {},
        "mapper": {
            "url": feed_url,
            "gzip": True,
            "maxResults": max_results,
        },
        "metadata": {"designer": {"x": x, "y": y}},
    }


def _groq_http_module(
    mod_id: int,
    name: str,
    system_prompt: str,
    user_prompt: str,
    groq_model: str,
    x: int,
    y: int,
    max_completion_tokens: int = 650,
) -> dict[str, Any]:
    body_payload: dict[str, Any] = {
        "model": groq_model,
        "temperature": 0.2,
        "max_completion_tokens": max_completion_tokens,
        "messages": [
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": user_prompt},
        ],
    }
    if groq_model.startswith("openai/gpt-oss"):
        body_payload["reasoning_effort"] = "low"
    return _http_send_data_module(
        mod_id=mod_id,
        name=name,
        url=GROQ_CHAT_COMPLETIONS_URL,
        method="post",
        headers=[
            {"name": "Authorization", "value": "Bearer {{1.groq_api_key}}"},
            {"name": "Content-Type", "value": "application/json"},
        ],
        x=x,
        y=y,
        body_type="raw",
        content_type="application/json",
        data=_render_iml_json_body(body_payload),
        parse_response=True,
        timeout=30,
    )


def _set_variables_module(
    mod_id: int,
    name: str,
    variables: list[dict[str, str]],
    x: int,
    y: int,
    scope: str = "execution",
) -> dict[str, Any]:
    return {
        "id": mod_id,
        "module": "util:SetVariables",
        "version": 1,
        "name": name,
        "parameters": {},
        "mapper": {
            "variables": variables,
            "scope": scope,
        },
        "metadata": {
            "designer": {"x": x, "y": y},
            "restore": {
                "expect": {
                    "variables": {"items": [None for _ in variables]},
                    "scope": {"label": "One execution" if scope == "execution" else "One cycle"},
                }
            },
        },
    }


def _get_variables_module(
    mod_id: int, name: str, variables: list[str], x: int, y: int
) -> dict[str, Any]:
    return {
        "id": mod_id,
        "module": "util:GetVariables",
        "version": 1,
        "name": name,
        "parameters": {},
        "mapper": {"variables": variables},
        "metadata": {
            "designer": {"x": x, "y": y},
            "restore": {
                "expect": {
                    "variables": {"mode": "chose", "label": "Variable names"}
                }
            },
        },
    }


def _text_aggregator_module(
    mod_id: int, name: str, feeder_id: int, text_expr: str, x: int, y: int
) -> dict[str, Any]:
    return {
        "id": mod_id,
        "module": "util:TextAggregator",
        "version": 1,
        "name": name,
        "parameters": {
            "rowDelimiter": " | ",
            "feeder": feeder_id,
        },
        "mapper": {"text": text_expr},
        "metadata": {"designer": {"x": x, "y": y}},
    }


def _sleep_module(mod_id: int, name: str, seconds: int, x: int, y: int) -> dict[str, Any]:
    return {
        "id": mod_id,
        "module": "util:FunctionSleep",
        "version": 1,
        "name": name,
        "parameters": {},
        "mapper": {"duration": str(seconds)},
        "metadata": {"designer": {"x": x, "y": y}},
    }


def _iml_json_safe(var_ref: str) -> str:
    """Emit a placeholder token expanded after JSON serialization into clean Make IML."""
    return f"__IML_SAFE_START__{var_ref}__IML_SAFE_END__"


def _render_iml_json_body(payload: dict[str, Any]) -> str:
    """Serialize an HTTP JSON body without mangling Make IML quotes inside {{...}}."""
    raw = json.dumps(payload, ensure_ascii=False)
    return re.sub(
        r"__IML_SAFE_START__(.*?)__IML_SAFE_END__",
        lambda m: (
            "{{replace(replace(replace("
            + m.group(1)
            + r'; "\\"; "\\\\"); "\""; "\\\""); newline; "\\n")}}'
        ),
        raw,
    )


def build_make_blueprint(
    groq_model: str = "openai/gpt-oss-20b",
    make_zone: str = "eu1.make.com",
    webhook_url: str = "",
) -> dict[str, Any]:
    """Build an import-ready, Free-plan compatible Make.com Scenario Blueprint JSON for the 5-agent workflow."""
    route_stocks = {
        "flow": [
            _rss_module(
                10,
                "Collect India Stock News (ET Markets)",
                "https://economictimes.indiatimes.com/markets/rssfeeds/1977021501.cms",
                600,
                -450,
                max_results=6,
            ),
            _text_aggregator_module(
                15,
                "Aggregate Stock Headlines (1 Bundle)",
                10,
                "{{replace(replace(10.title; \"\\\"\"; \"'\"); newline; \" \")}}",
                850,
                -450,
            ),
            _http_get_module(
                11,
                "Fetch NIFTY 50 Live Quote",
                "https://query1.finance.yahoo.com/v8/finance/chart/%5ENSEI?interval=1d&range=5d",
                1100,
                -450,
            ),
            _http_get_module(
                12,
                "Fetch S&P 500 Live Quote",
                "https://query1.finance.yahoo.com/v8/finance/chart/%5EGSPC?interval=1d&range=5d",
                1350,
                -450,
            ),
            _groq_http_module(
                13,
                "Groq Stocks Specialist Agent",
                AGENT_PROMPTS["stocks_agent"]["system"],
                (
                    "Stock headlines: "
                    + _iml_json_safe("15.text")
                    + " | NIFTY price: {{11.data.chart.result[1].meta.regularMarketPrice}}"
                    + " | S&P 500 price: {{12.data.chart.result[1].meta.regularMarketPrice}}"
                ),
                groq_model,
                1600,
                -450,
            ),
            _set_variables_module(
                14,
                "Save Stocks Agent Brief",
                [
                    {
                        "name": "stocks_summary",
                        "value": "{{ifempty(13.data.choices[1].message.content; 15.text)}}",
                    }
                ],
                1850,
                -450,
            ),
        ]
    }

    route_mnc = {
        "flow": [
            _rss_module(
                20,
                "Collect India MNC News (LiveMint Companies)",
                "https://www.livemint.com/rss/companies",
                600,
                -150,
                max_results=6,
            ),
            _text_aggregator_module(
                24,
                "Aggregate India Corporate Headlines",
                20,
                "{{replace(replace(20.title; \"\\\"\"; \"'\"); newline; \" \")}}",
                850,
                -150,
            ),
            _rss_module(
                21,
                "Collect Global Tech & MNC News (CNBC Tech)",
                "https://www.cnbc.com/id/19854910/device/rss/rss.html",
                1100,
                -150,
                max_results=6,
            ),
            _text_aggregator_module(
                25,
                "Aggregate Global/India MNC Headlines",
                21,
                "{{replace(replace(21.title; \"\\\"\"; \"'\"); newline; \" \")}}",
                1350,
                -150,
            ),
            _groq_http_module(
                22,
                "Groq Big MNCs Specialist Agent",
                AGENT_PROMPTS["mnc_agent"]["system"],
                (
                    "India Corporate: "
                    + _iml_json_safe("24.text")
                    + " | Global/India MNCs: "
                    + _iml_json_safe("25.text")
                ),
                groq_model,
                1600,
                -150,
            ),
            _set_variables_module(
                23,
                "Save MNC Agent Brief",
                [
                    {
                        "name": "mnc_summary",
                        "value": "{{ifempty(22.data.choices[1].message.content; 24.text)}}",
                    }
                ],
                1850,
                -150,
            ),
        ]
    }

    route_metals = {
        "flow": [
            _http_get_module(
                30,
                "Fetch Gold COMEX Quote (GC=F)",
                "https://query1.finance.yahoo.com/v8/finance/chart/GC=F?interval=1d&range=5d",
                600,
                150,
            ),
            _http_get_module(
                31,
                "Fetch Silver COMEX Quote (SI=F)",
                "https://query1.finance.yahoo.com/v8/finance/chart/SI=F?interval=1d&range=5d",
                850,
                150,
            ),
            _http_get_module(
                32,
                "Fetch USD/INR FX Rate",
                "https://query1.finance.yahoo.com/v8/finance/chart/USDINR=X?interval=1d&range=5d",
                1100,
                150,
            ),
            _set_variables_module(
                33,
                "Compute Gold-Silver Spread & INR Parity",
                [
                    {"name": "gold_usd", "value": "{{30.data.chart.result[1].meta.regularMarketPrice}}"},
                    {"name": "silver_usd", "value": "{{31.data.chart.result[1].meta.regularMarketPrice}}"},
                    {"name": "usdinr", "value": "{{32.data.chart.result[1].meta.regularMarketPrice}}"},
                    {
                        "name": "usd_oz_spread",
                        "value": "{{round(30.data.chart.result[1].meta.regularMarketPrice - 31.data.chart.result[1].meta.regularMarketPrice; 2)}}",
                    },
                    {
                        "name": "gold_silver_ratio",
                        "value": "{{round(30.data.chart.result[1].meta.regularMarketPrice / 31.data.chart.result[1].meta.regularMarketPrice; 2)}}",
                    },
                    {
                        "name": "gold_inr_10g_parity",
                        "value": "{{round((30.data.chart.result[1].meta.regularMarketPrice / 31.1034768) * 10 * 32.data.chart.result[1].meta.regularMarketPrice; 2)}}",
                    },
                    {
                        "name": "silver_inr_1kg_parity",
                        "value": "{{round((31.data.chart.result[1].meta.regularMarketPrice / 31.1034768) * 1000 * 32.data.chart.result[1].meta.regularMarketPrice; 2)}}",
                    },
                ],
                1350,
                150,
            ),
            _groq_http_module(
                34,
                "Groq Gold & Silver Spread Agent",
                AGENT_PROMPTS["metals_agent"]["system"],
                (
                    "Gold USD/oz: {{33.gold_usd}}, Silver USD/oz: {{33.silver_usd}}, "
                    "USD/oz Spread: {{33.usd_oz_spread}}, Gold-Silver Ratio: {{33.gold_silver_ratio}}, "
                    "USD/INR: {{33.usdinr}}, Gold INR/10g parity: {{33.gold_inr_10g_parity}}, "
                    "Silver INR/1kg parity: {{33.silver_inr_1kg_parity}}."
                ),
                groq_model,
                1600,
                150,
            ),
            _set_variables_module(
                35,
                "Save Metals Agent Brief",
                [
                    {
                        "name": "metals_summary",
                        "value": "{{ifempty(34.data.choices[1].message.content; 33.gold_silver_ratio)}}",
                    }
                ],
                1850,
                150,
            ),
        ]
    }

    route_geopolitics = {
        "flow": [
            _http_get_module(
                42,
                "Fetch Brent Crude Oil (BZ=F)",
                "https://query1.finance.yahoo.com/v8/finance/chart/BZ=F?interval=1d&range=5d",
                600,
                450,
            ),
            _rss_module(
                40,
                "Collect World & Conflict News (BBC World)",
                "https://feeds.bbci.co.uk/news/world/rss.xml",
                850,
                450,
                max_results=4,
            ),
            _text_aggregator_module(
                45,
                "Aggregate BBC World Headlines",
                40,
                "{{replace(replace(40.title; \"\\\"\"; \"'\"); newline; \" \")}}",
                1100,
                450,
            ),
            _rss_module(
                41,
                "Collect Global Macro & Geopolitics News (CNBC World)",
                "https://www.cnbc.com/id/100727362/device/rss/rss.html",
                1350,
                450,
                max_results=4,
            ),
            _text_aggregator_module(
                46,
                "Aggregate War & Market Headlines",
                41,
                "{{replace(replace(41.title; \"\\\"\"; \"'\"); newline; \" \")}}",
                1600,
                450,
            ),
            _groq_http_module(
                43,
                "Groq War & World Market Impact Agent",
                AGENT_PROMPTS["geopolitics_agent"]["system"],
                (
                    "Brent Crude USD/bbl: {{42.data.chart.result[1].meta.regularMarketPrice}} | "
                    "BBC World: "
                    + _iml_json_safe("45.text")
                    + " | War/Market Wire: "
                    + _iml_json_safe("46.text")
                ),
                groq_model,
                1850,
                450,
            ),
            _set_variables_module(
                44,
                "Save Geopolitics Agent Brief",
                [
                    {
                        "name": "geo_summary",
                        "value": "{{ifempty(43.data.choices[1].message.content; 45.text)}}",
                    }
                ],
                2100,
                450,
            ),
        ]
    }

    coordinator_model = (
        "qwen/qwen3.8-27b" if groq_model.startswith("openai/gpt-oss") else groq_model
    )
    coordinator_flow: list[dict[str, Any]] = [
        _get_variables_module(
            50,
            "Gather All 4 Specialist Agent Briefs",
            ["stocks_summary", "mnc_summary", "metals_summary", "geo_summary"],
            600,
            750,
        ),
        _sleep_module(
            54,
            "Pause 5s Before Coordinator (Rate-Limit Buffer)",
            5,
            800,
            750,
        ),
        _groq_http_module(
            51,
            "Groq Chief Coordinator Agent (Executive Summary)",
            AGENT_PROMPTS["coordinator_agent"]["system"],
            (
                "Synthesize a complete detailed summary across: "
                "1. Stocks: "
                + _iml_json_safe("substring(50.stocks_summary; 0; 900)")
                + " | 2. Big MNCs (India & Global): "
                + _iml_json_safe("substring(50.mnc_summary; 0; 900)")
                + " | 3. Gold & Silver Difference: "
                + _iml_json_safe("substring(50.metals_summary; 0; 900)")
                + " | 4. War & World Market News: "
                + _iml_json_safe("substring(50.geo_summary; 0; 900)")
            ),
            coordinator_model,
            1050,
            750,
            max_completion_tokens=1100,
        ),
        _set_variables_module(
            52,
            "Final Executive Summary Output",
            [
                {"name": "generated_at", "value": "{{1.run_timestamp}}"},
                {
                    "name": "final_executive_summary",
                    "value": "{{ifempty(51.data.choices[1].message.content; 50.stocks_summary)}}",
                },
            ],
            1300,
            750,
        ),
    ]

    if webhook_url:
        coordinator_flow.append(
            _http_send_data_module(
                mod_id=53,
                name="Deliver Summary to Webhook",
                url=webhook_url,
                method="post",
                headers=[{"name": "Content-Type", "value": "application/json"}],
                x=1500,
                y=750,
                body_type="raw",
                content_type="application/json",
                data=_render_iml_json_body(
                    {
                        "generated_at": "{{1.run_timestamp}}",
                        "model": groq_model,
                        "executive_summary": _iml_json_safe("52.final_executive_summary"),
                    }
                ),
                parse_response=False,
                timeout=15,
            )
        )

    route_coordinator = {"flow": coordinator_flow}

    blueprint: dict[str, Any] = {
        "name": "Autonomous Market, MNC, Gold-Silver & War News Agents (Groq)",
        "flow": [
            _set_variables_module(
                1,
                "STEP 1 - Paste Groq API Key Here",
                [
                    {"name": "groq_api_key", "value": "REPLACE_WITH_YOUR_GROQ_API_KEY"},
                    {"name": "groq_model", "value": groq_model},
                    {"name": "run_timestamp", "value": "{{now}}"},
                    {"name": "stocks_summary", "value": "No stock updates collected."},
                    {"name": "mnc_summary", "value": "No MNC updates collected."},
                    {"name": "metals_summary", "value": "No metals updates collected."},
                    {"name": "geo_summary", "value": "No geopolitical updates collected."},
                ],
                0,
                0,
            ),
            {
                "id": 2,
                "module": "builtin:BasicRouter",
                "version": 1,
                "name": "Orchestrate 4 Specialist Agents + Coordinator",
                "mapper": None,
                "metadata": {"designer": {"x": 300, "y": 0}},
                "routes": [
                    route_stocks,
                    route_mnc,
                    route_metals,
                    route_geopolitics,
                    route_coordinator,
                ],
            },
        ],
        "metadata": {
            "instant": False,
            "version": 1,
            "scenario": {
                "roundtrips": 1,
                "maxErrors": 3,
                "autoCommit": True,
                "autoCommitTriggerLast": True,
                "sequential": False,
                "confidential": False,
                "dataloss": False,
                "dlq": False,
            },
            "designer": {"orphans": []},
            "zone": make_zone,
        },
    }
    return blueprint


def build_make_free_webhook_blueprint(make_zone: str = "eu1.make.com") -> dict[str, Any]:
    """Build a Make.com Free-Plan Webhook Receiver scenario (no Make API or paid plan needed)."""
    return {
        "name": "Market Intel Agent Digest Receiver (Free Webhook)",
        "flow": [
            {
                "id": 1,
                "module": "gateway:CustomWebHook",
                "version": 1,
                "name": "Receive Digest from Local Groq Multi-Agent CLI",
                "parameters": {},
                "mapper": {},
                "metadata": {"designer": {"x": 0, "y": 0}},
            },
            _set_variables_module(
                2,
                "Extract Executive Digest & Metals Spread Fields",
                [
                    {"name": "headline", "value": "{{1.overall_headline}}"},
                    {"name": "generated_at", "value": "{{1.generated_at}}"},
                    {"name": "executive_summary", "value": "{{1.executive_summary}}"},
                    {"name": "gold_silver_ratio", "value": "{{1.digest.metals.metrics.gold_silver_ratio}}"},
                    {"name": "markdown_report", "value": "{{1.markdown_report}}"},
                ],
                300,
                0,
            ),
            {
                "id": 3,
                "module": "gateway:WebhookRespond",
                "version": 1,
                "name": "Acknowledge Agent Digest",
                "parameters": {},
                "mapper": {
                    "status": "200",
                    "body": "{\"status\":\"received\",\"headline\":\"{{2.headline}}\"}",
                    "headers": [{"key": "Content-Type", "value": "application/json"}],
                },
                "metadata": {"designer": {"x": 600, "y": 0}},
            },
        ],
        "metadata": {
            "instant": True,
            "version": 1,
            "scenario": {
                "roundtrips": 1,
                "maxErrors": 3,
                "autoCommit": True,
                "autoCommitTriggerLast": True,
                "sequential": False,
                "confidential": False,
                "dataloss": False,
                "dlq": False,
            },
            "designer": {"orphans": []},
            "zone": make_zone,
        },
    }


def _collect_modules(flow: list[dict[str, Any]]) -> list[dict[str, Any]]:
    modules: list[dict[str, Any]] = []
    for mod in flow:
        modules.append(mod)
        for route in mod.get("routes", []):
            modules.extend(_collect_modules(route.get("flow", [])))
        if isinstance(mod.get("onerror"), list):
            modules.extend(_collect_modules(mod["onerror"]))
    return modules


def validate_make_blueprint(
    blueprint: dict[str, Any], require_router: bool = True
) -> list[str]:
    """Validate structural integrity, unique module IDs, and mapping references."""
    errors: list[str] = []
    for key in ("name", "flow", "metadata"):
        if key not in blueprint:
            errors.append(f"Missing root key '{key}'.")
    flow = blueprint.get("flow")
    if not isinstance(flow, list) or not flow:
        errors.append("'flow' must be a non-empty list of modules.")
        return errors

    modules = _collect_modules(flow)
    ids: list[int] = []
    for mod in modules:
        mod_id = mod.get("id")
        if not isinstance(mod_id, int) or mod_id <= 0:
            errors.append(f"Invalid module id: {mod_id!r}")
        else:
            ids.append(mod_id)
        if not mod.get("module"):
            errors.append(f"Module {mod_id} missing 'module' identifier.")
        if "version" not in mod:
            errors.append(f"Module {mod_id} missing 'version'.")

    if len(ids) != len(set(ids)):
        errors.append("Duplicate module IDs detected in blueprint.")

    valid_ids = set(ids)
    serialized = json.dumps(flow)
    for ref in re.findall(r"\{\{(\d+)\.", serialized):
        ref_id = int(ref)
        if ref_id not in valid_ids:
            errors.append(f"Reference '{{{{{ref_id}.*}}}}' points to non-existent module id {ref_id}.")

    for mod in modules:
        feeder = mod.get("parameters", {}).get("feeder")
        if feeder is not None and feeder not in valid_ids:
            errors.append(f"Module {mod.get('id')} feeder={feeder} points to non-existent module.")
        if mod.get("module") == "rss:ActionReadArticles":
            if not isinstance(mod.get("mapper", {}).get("gzip"), bool):
                errors.append(f"RSS module {mod.get('id')} must define boolean 'gzip' in mapper.")
        if mod.get("module") == "util:GetVariables":
            vars_list = mod.get("mapper", {}).get("variables")
            if not isinstance(vars_list, list) or not vars_list:
                errors.append(
                    f"GetVariables module {mod.get('id')} must define non-empty 'variables' list in mapper."
                )
        if mod.get("module") == "http:ActionSendData":
            mapper = mod.get("mapper", {})
            for req_bool in (
                "useQuerystring",
                "useMtls",
                "gzip",
                "followRedirect",
                "rejectUnauthorized",
                "shareCookies",
                "serializeUrl",
                "parseResponse",
            ):
                if not isinstance(mapper.get(req_bool), bool):
                    errors.append(
                        f"HTTP module {mod.get('id')} must define boolean '{req_bool}' in mapper."
                    )

    if require_router:
        routers = [m for m in modules if m.get("module") == "builtin:BasicRouter"]
        if not routers:
            errors.append("Expected a 'builtin:BasicRouter' orchestrator module.")
        elif len(routers[0].get("routes", [])) < 5:
            errors.append("Expected 5 router branches (4 specialist agents + 1 coordinator).")

    if "{{var.team." in serialized or "{{var.organization." in serialized:
        errors.append("Avoid paid-only Team/Organization custom variables ({{var.team.*}}) for Make Free plan compatibility.")

    if "news.google.com" in serialized:
        errors.append("Avoid news.google.com RSS URLs in Make blueprints because Make cloud IPs get 429 rate-limited.")

    return errors


def prepare_make_artifacts(settings: Settings) -> tuple[Path, Path, list[str]]:
    """Generate and validate Make.com Free-plan compatible blueprints and prompt specs."""
    out_dir = settings.make_workflows_dir
    out_dir.mkdir(parents=True, exist_ok=True)

    blueprint = build_make_blueprint(
        groq_model=settings.groq_model,
        make_zone=settings.make_zone,
        webhook_url=settings.make_webhook_url or "",
    )
    webhook_blueprint = build_make_free_webhook_blueprint(make_zone=settings.make_zone)
    errors = validate_make_blueprint(blueprint, require_router=True)
    errors.extend(validate_make_blueprint(webhook_blueprint, require_router=False))

    blueprint_path = out_dir / "market_intel_make_blueprint.json"
    webhook_bp_path = out_dir / "make_free_webhook_blueprint.json"
    prompts_path = out_dir / "make_agent_prompts.json"

    blueprint_path.write_text(json.dumps(blueprint, indent=2, ensure_ascii=False), encoding="utf-8")
    webhook_bp_path.write_text(
        json.dumps(webhook_blueprint, indent=2, ensure_ascii=False), encoding="utf-8"
    )
    prompts_path.write_text(
        json.dumps(
            {
                "groq_endpoint": GROQ_CHAT_COMPLETIONS_URL,
                "recommended_model": settings.groq_model,
                "agents": AGENT_PROMPTS,
                "free_plan_setup_note": (
                    "In Make.com Free plan, replace REPLACE_WITH_YOUR_GROQ_API_KEY in Module 1 "
                    "(Tools: Set multiple variables) inside the Make UI, or import "
                    "make_free_webhook_blueprint.json and set MAKE_WEBHOOK_URL in .env."
                ),
            },
            indent=2,
            ensure_ascii=False,
        ),
        encoding="utf-8",
    )
    return blueprint_path, prompts_path, errors


async def deploy_make_scenario(
    settings: Settings, interval_minutes: int = 360
) -> dict[str, Any]:
    """Upload the prepared blueprint to Make.com via API v2 POST /api/v2/scenarios."""
    if not settings.make_api_key:
        raise RuntimeError("MAKE_API_KEY is required to deploy directly to Make.com.")
    if not settings.make_team_id:
        raise RuntimeError("MAKE_TEAM_ID is required to deploy directly to Make.com.")

    blueprint_path, _, errors = prepare_make_artifacts(settings)
    if errors:
        raise RuntimeError(f"Blueprint validation failed: {errors}")

    blueprint_str = blueprint_path.read_text(encoding="utf-8")
    scheduling_str = json.dumps({"type": "indefinitely", "interval": interval_minutes})

    url = f"https://{settings.make_zone}/api/v2/scenarios"
    headers = {
        "Authorization": f"Token {settings.make_api_key}",
        "Content-Type": "application/json",
        "Accept": "application/json",
    }
    body = {
        "name": "Autonomous Market, MNC, Gold-Silver & War News Agents (Groq)",
        "teamId": settings.make_team_id,
        "blueprint": blueprint_str,
        "scheduling": scheduling_str,
    }
    async with httpx.AsyncClient(timeout=20.0) as client:
        resp = await client.post(url, headers=headers, json=body)
        resp.raise_for_status()
        return resp.json()
