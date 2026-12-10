"""Optional Make.com webhook integration to push finished intelligence digests."""

from __future__ import annotations

import httpx

from market_agent.models import ExecutiveDigest


async def post_make_webhook(
    webhook_url: str, digest: ExecutiveDigest, markdown_report: str, timeout_seconds: float = 12.0
) -> tuple[bool, str]:
    """POST the structured digest and Markdown summary to a Make.com Custom Webhook."""
    payload = {
        "generated_at": digest.generated_at,
        "overall_headline": digest.overall_headline,
        "execution_mode": digest.execution_mode,
        "executive_summary": digest.executive_summary,
        "markdown_report": markdown_report,
        "digest": digest.model_dump(),
    }
    try:
        async with httpx.AsyncClient(timeout=timeout_seconds) as client:
            resp = await client.post(webhook_url, json=payload)
            resp.raise_for_status()
            return True, f"HTTP {resp.status_code}"
    except Exception as exc:
        return False, str(exc)
