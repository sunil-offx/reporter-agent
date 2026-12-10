"""Unit tests for Make.com scenario blueprint generation and validation."""

import json
from pathlib import Path

from market_agent.config import Settings
from market_agent.workflows.make_blueprint import (
    GROQ_CHAT_COMPLETIONS_URL,
    build_make_blueprint,
    build_make_free_webhook_blueprint,
    prepare_make_artifacts,
    validate_make_blueprint,
)


def test_build_and_validate_make_blueprint() -> None:
    bp = build_make_blueprint(groq_model="openai/gpt-oss-20b", make_zone="eu1.make.com")
    errors = validate_make_blueprint(bp)
    assert errors == []

    serialized = json.dumps(bp)
    assert GROQ_CHAT_COMPLETIONS_URL in serialized
    assert "openai/gpt-oss-20b" in serialized
    assert "{{var.team." not in serialized
    assert "news.google.com" not in serialized
    assert "example.invalid" not in serialized
    assert "util:TextAggregator" in serialized
    assert "__IML_SAFE" not in serialized
    groq_stocks_data = bp["flow"][1]["routes"][0]["flow"][4]["mapper"]["data"]
    assert '{{replace(replace(replace(15.text; "\\\\"; "\\\\\\\\"); "\\""; "\\\\\\""); newline; "\\\\n")}}' in groq_stocks_data
    assert '"reasoning_effort": "low"' in groq_stocks_data
    rss_stocks = bp["flow"][1]["routes"][0]["flow"][0]
    assert rss_stocks["mapper"]["gzip"] is True
    http_nifty = bp["flow"][1]["routes"][0]["flow"][2]
    assert http_nifty["mapper"]["useQuerystring"] is False
    assert http_nifty["mapper"]["useMtls"] is False
    assert http_nifty["mapper"]["gzip"] is True
    get_vars = bp["flow"][1]["routes"][4]["flow"][0]
    assert get_vars["module"] == "util:GetVariables"
    assert get_vars["mapper"]["variables"] == [
        "stocks_summary",
        "mnc_summary",
        "metals_summary",
        "geo_summary",
    ]
    coord_sleep = bp["flow"][1]["routes"][4]["flow"][1]
    assert coord_sleep["module"] == "util:FunctionSleep"
    coord_groq = bp["flow"][1]["routes"][4]["flow"][2]
    assert "qwen/qwen3.8-27b" in coord_groq["mapper"]["data"]
    assert len(bp["flow"][1]["routes"]) == 5


def test_build_and_validate_free_webhook_blueprint() -> None:
    bp = build_make_free_webhook_blueprint(make_zone="eu1.make.com")
    errors = validate_make_blueprint(bp, require_router=False)
    assert errors == []
    assert bp["flow"][0]["module"] == "gateway:CustomWebHook"


def test_validate_detects_broken_module_reference() -> None:
    bp = build_make_blueprint()
    bp["flow"][1]["routes"][0]["flow"][3]["mapper"]["data"] = "{{9999.nonexistent}}"
    errors = validate_make_blueprint(bp)
    assert any("9999" in e for e in errors)


def test_prepare_make_artifacts_writes_files(tmp_path: Path) -> None:
    settings = Settings(root_dir=tmp_path, groq_model="openai/gpt-oss-20b")
    bp_path, prompts_path, errors = prepare_make_artifacts(settings)
    assert errors == []
    assert bp_path.exists()
    assert (tmp_path / "make_workflows" / "make_free_webhook_blueprint.json").exists()
    assert prompts_path.exists()
    bp_json = json.loads(bp_path.read_text(encoding="utf-8"))
    assert bp_json["metadata"]["zone"] == "eu1.make.com"
