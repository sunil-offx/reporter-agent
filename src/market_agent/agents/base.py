"""Base class for autonomous domain intelligence agents."""

from __future__ import annotations

from abc import ABC, abstractmethod
from typing import Any

from market_agent.config import Settings
from market_agent.llm import AgentTool, GroqAgentClient
from market_agent.models import AgentFinding, NewsArticle


class BaseSpecialistAgent(ABC):
    """Autonomous specialist agent supporting Groq tool-calling + deterministic fallback."""

    name: str
    domain: str

    def __init__(self, settings: Settings, llm: GroqAgentClient) -> None:
        self.settings = settings
        self.llm = llm

    @abstractmethod
    def system_prompt(self) -> str:
        """Return role, grounding rules, and JSON output schema for Groq."""

    @abstractmethod
    def build_tools(self, state: dict[str, Any]) -> list[AgentTool]:
        """Register callable tools and store fetched artifacts into shared state."""

    @abstractmethod
    async def precollect_grounded_data(self, state: dict[str, Any]) -> list[str]:
        """Deterministic collector fallback (or baseline grounding) into state."""

    @abstractmethod
    def synthesize_fallback(self, state: dict[str, Any], tools_used: list[str], reason: str) -> AgentFinding:
        """Build a rich grounded finding directly from collected tool metrics/articles."""

    def user_prompt(self) -> str:
        return (
            f"Run your autonomous collection and analysis workflow for domain '{self.domain}'. "
            "First call ALL relevant data/news tools available to you so every price, change %, and headline is grounded in live tool output. "
            "Never invent prices or facts. Then return ONLY the requested JSON object."
        )

    async def run(self) -> AgentFinding:
        """Execute this specialist agent autonomously."""
        state: dict[str, Any] = {"articles": [], "quotes": [], "extra": {}}
        if self.llm.is_enabled:
            tools = self.build_tools(state)
            try:
                parsed, tools_used = await self.llm.run_tool_loop(
                    system_prompt=self.system_prompt(),
                    user_prompt=self.user_prompt(),
                    tools=tools,
                    max_steps=5,
                )
                # Ensure baseline data exists if model skipped a tool
                if not state.get("articles") and not state.get("quotes") and not state.get("extra"):
                    extra_tools = await self.precollect_grounded_data(state)
                    tools_used.extend(extra_tools)
                return self._build_finding_from_llm(parsed, state, tools_used)
            except Exception as exc:
                tools_used = await self.precollect_grounded_data(state)
                try:
                    grounded = self.synthesize_fallback(state, tools_used, reason="precollected")
                    parsed = await self.llm.complete_json(
                        system_prompt=(
                            f"You are {self.name} covering {self.domain}. "
                            "Synthesize the verified market metrics and headlines into concise intelligence. "
                            "Respond ONLY with JSON: "
                            '{"headline": string, "key_takeaways": [string], "risks_and_signals": [string], "narrative_summary": string}.'
                        ),
                        user_prompt=grounded.model_dump_json(),
                        max_tokens=1400,
                    )
                    return self._build_finding_from_llm(parsed, state, tools_used)
                except Exception:
                    return self.synthesize_fallback(
                        state,
                        tools_used,
                        reason=f"groq-fallback ({type(exc).__name__})",
                    )

        tools_used = await self.precollect_grounded_data(state)
        return self.synthesize_fallback(
            state,
            tools_used,
            reason="local-grounded-analytical (set GROQ_API_KEY for Groq LPU reasoning)",
        )

    def _build_finding_from_llm(
        self, parsed: dict[str, Any], state: dict[str, Any], tools_used: list[str]
    ) -> AgentFinding:
        articles: list[NewsArticle] = state.get("articles", [])
        metrics = state.get("extra", {}).get("metrics") or self._default_metrics(state)
        return AgentFinding(
            agent_name=self.name,
            domain=self.domain,
            execution_mode=f"groq:{self.llm.model}",
            headline=str(parsed.get("headline") or f"{self.domain} Market Update"),
            key_takeaways=[str(x) for x in parsed.get("key_takeaways", [])][:7],
            risks_and_signals=[str(x) for x in parsed.get("risks_and_signals", [])][:5],
            narrative_summary=str(parsed.get("narrative_summary") or ""),
            metrics=metrics,
            top_stories=articles[:8],
            tools_used=list(dict.fromkeys(tools_used)),
        )

    def _default_metrics(self, state: dict[str, Any]) -> dict[str, Any]:
        quotes = state.get("quotes", [])
        return {
            "quotes": [q.model_dump() for q in quotes],
            "article_count": len(state.get("articles", [])),
        }
